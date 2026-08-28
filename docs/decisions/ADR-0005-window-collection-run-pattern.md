# ADR-0005 Window 기반 수집과 Collection Run 사용

## 상태

Accepted

## 맥락과 문제

나라장터의 공고 목록과 여러 보강 API는 일정 기간을 지정해 여러 건을 한꺼번에 조회할 수 있다. Mate의 정기 수집과 과거 데이터 백필에서 공고마다 API를 한 번씩 호출하면 공고 수에 비례해 호출량이 커지고, API 종류가 늘수록 복구 흐름도 복잡해진다.

기간 조회 응답에는 이번 실행에서 새로 발견한 공고뿐 아니라 다른 업무 종류나 기존 공고의 행이 함께 들어올 수 있다. 또한 어떤 공고가 보강 API 응답에 없을 때는 페이지 원본만으로 다음 상태를 구분할 수 없다.

- 아직 다음 페이지를 수집하지 않았다.
- 외부 호출 또는 Backend 처리가 실패했다.
- 모든 페이지를 정상 처리했지만 그 공고의 행이 실제로 없었다.

이 구분을 하려면 단순한 페이지 저장보다 큰 실행 경계가 필요하다.

- **Window**: 외부 API에 요청한 시작 시각과 종료 시각의 범위
- **Collection Run**: 같은 목적과 window를 공유하는 한 번의 수집 실행 묶음
- **Operation**: run 안의 공고 목록, 면허제한 같은 이름 있는 수집 작업
- **Readiness**: 해당 operation의 비동기 처리가 끝나 최종 완료 판단을 해도 되는지 보여 주는 조회 시점의 상태

## 검토한 대안

### 모든 공고를 단건으로 수집

특정 공고 한 건을 확인하거나 복구하기 쉽다. 그러나 정기 대량 수집과 백필에서는 호출량이 많고, 여러 보강 API의 진행 상태를 공고별로 조립해야 한다.

### 페이지 원본만 독립적으로 저장

각 API 응답은 보존할 수 있다. 하지만 모든 페이지를 끝까지 처리했다는 닫힘 신호가 없으므로, 응답에 없던 공고를 `미수집`과 `행 없음` 중 하나로 확정할 수 없다.

### Window와 Collection Run을 함께 사용

대량 호출 수를 줄이고 한 실행의 대상과 종료 시점을 명시할 수 있다. 대신 Backend가 run과 operation 상태를 저장하고 Airflow가 명시적으로 완료를 알려야 한다.

## 결정

정기 대량 수집과 백필의 기본 단위는 window다. 공고번호 기반 단건 조회는 수동 복구, 디버깅과 window 응답만으로 해결되지 않은 대상의 보완에 사용한다.

Airflow는 실행을 시작할 때 다음 정보를 가진 collection run을 Backend에 만든다.

- 같은 논리 실행을 식별하는 멱등 key
- 수집 모드와 window 시작·종료 시각
- 이번 run에서 수행할 operation 목록

각 외부 API 페이지는 `collectionRunId`, operation과 페이지 식별 정보를 포함해 Backend에 전달한다. Backend는 중복 요청 key를 검사해 같은 논리 페이지를 중복 반영하지 않는다.

한 operation의 흐름은 다음과 같다.

1. Airflow가 외부 API의 모든 페이지를 Backend에 전달한다.
2. Backend가 각 Source Payload를 비동기로 정규화한다. Source Payload는 외부 API에서 받은 원본 응답 묶음이다.
3. Airflow가 readiness를 확인한다. 처리 중 Job이 있으면 기다리고, 전체 실패 Job이 있으면 성공 완료로 진행하지 않는다.
4. 모든 처리가 끝나면 Airflow가 operation complete를 호출한다.
5. Backend는 완료 DB transaction 안에서 조건을 다시 검사하고 operation과 run 상태를 확정한다. **Transaction**은 관련 변경을 모두 성공시키거나 모두 취소하는 저장 단위다.

Operation complete는 단순한 성공 로그가 아니라 “이 operation의 대상 집합이 닫혔다”는 선언이다. 공고 목록이 만든 run 기준 공고와 면허제한·참가가능지역 응답을 비교해 다음처럼 상태를 확정할 수 있다.

```text
이번 run 기준 공고: A, B, C
보강 API 응답:      A, C, D

A, C -> 이번 run 대상이고 응답 행이 있음: HAS_ROWS
B    -> 모든 페이지를 처리했지만 응답 행이 없음: NO_ROWS
D    -> 이번 run 대상 밖: 원본에는 보존하고 정규화 결과에서는 제외
```

`NO_ROWS`는 먼저 “이 collection run에서 해당 operation을 끝까지 처리했지만 원천 API 응답 행을 찾지 못했다”는 수집 상태다. 참가가능지역처럼 현재 제품 계약이 정상적인 0건을 `제한 없음`으로 표시하는 항목도 있지만, 이 표시 정책을 모든 operation의 법적 의미로 일반화하지 않는다.

공고번호 같은 필수 식별자가 없어 run 소속 여부를 판단할 수 없는 행은 범위 밖 제외가 아니라 원본 item 실패다. 응답 전체 구조가 잘못된 경우에는 Source Payload 처리 실패로 남긴다.

### 공고가 없는 정상 실행

신규 공고가 0건인 window도 정상 결과다. 다만 공고 목록 operation은 성공적으로 처리된 빈 Source Payload가 있어야 `실제로 0건이었다`고 확정할 수 있다.

공고 목록이 0건으로 완료되면 면허제한과 참가가능지역은 외부 API 호출을 생략할 수 있다. 보강 대상이 없기 때문이다. 그래도 등록된 각 operation의 complete 호출은 생략하지 않는다. Backend가 공고 목록 완료만으로 나머지 operation을 암묵적으로 완료하지 않기 때문이다.

### Operation마다 다른 대상 범위

Collection run은 실행 추적 경계이지 모든 operation의 도메인 연결 범위를 같게 만드는 규칙은 아니다.

- 면허제한과 참가가능지역은 이번 run의 기준 공고만 정규화한다.
- 기초금액은 공고 등록보다 늦게 공개될 수 있으므로 공고번호와 차수로 기존 활성 공고까지 연결할 수 있다. 이때도 run은 원본 출처와 readiness 집계에 사용한다.
- 구매품목과 개찰·낙찰 결과처럼 대상별 진행 상태가 필요한 operation은 run 안에 대상 snapshot이나 단계별 완료 조건을 추가한다. **Snapshot**은 실행 시작 시점의 대상 집합을 고정해 둔 기록이다.

즉 공통 run 계약 위에 operation별 대상 선택과 완료 규칙을 둔다.

## 결과와 트레이드오프

좋아지는 점:

- 정기 수집과 백필의 외부 API 호출량을 줄일 수 있다.
- 한 run 안에서 어느 operation이 대기·완료·실패했는지 추적할 수 있다.
- `미수집`, `처리 실패`, `정상적인 행 없음`을 구분할 수 있다.
- 같은 실행 key와 페이지 요청 key를 재사용해 Airflow 재시도를 멱등하게 처리할 수 있다.
- 공통 실행 모델을 유지하면서 operation마다 다른 대상 선택 규칙을 적용할 수 있다.

감수하는 점:

- Backend에 run, operation, 대상 snapshot과 완료 불변식을 저장하는 상태 모델이 필요하다.
- Airflow는 페이지 전달만이 아니라 readiness 확인과 명시적 complete 또는 failure 호출까지 책임져야 한다.
- `NO_ROWS`를 법적·업무적 의미로 과장하지 않도록 조회 API와 운영 화면에서 수집 상태임을 분명히 해야 한다.
- 늦게 공개되는 데이터는 현재 run 기준 공고만으로 연결할 수 없어 operation별 예외 규칙이 필요하다.

## 검증과 근거

- 현재 통합 공고 수집 DAG는 30분 window를 기준으로 공고 목록과 보강 operation을 한 collection run에 등록하고, 페이지 전달 뒤 각각 readiness와 complete를 거친다.
- Backend는 같은 run key의 재요청을 기존 run으로 돌려주고, run·operation·페이지 중복과 완료 뒤 신규 원본 접수를 제한한다.
- Readiness 구현은 처리 중·성공·부분 성공·실패 Job 수를 집계하고, 완료 시 transaction에서 같은 조건을 다시 검증한다.
- Backend 테스트는 빈 공고 목록, 대상 없는 보강 작업, run 밖 item 제외, 처리 중 Job, 전체 실패 Job과 동시 완료 요청을 서로 다른 상태로 검증한다.
- 기초금액, 구매품목과 개찰·낙찰 결과 구현은 공통 run을 사용하면서도 대상 snapshot과 완료 조건을 operation별로 확장한다.

## 관련 문서

- [나라장터 수집 Runtime 개요](../runtime/collection/overview.md)
- [Source payload 처리](../runtime/collection/source-payload-processing.md)
- [공고 보강 수집 operation](../runtime/collection/enrichment-operations.md)
- [ADR-0001 Airflow를 주 수집 오케스트레이터로 사용](ADR-0001-use-airflow-for-collection.md)
- [ADR-0006 Backend 소유 비동기 Source Payload 처리 Job 사용](ADR-0006-backend-owned-async-source-payload-processing.md)

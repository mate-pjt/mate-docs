# ADR-0005 Window 기반 보강 수집과 Collection Run 사용

## 상태

Accepted

## 배경

Mate는 나라장터 공고를 추천 가능한 데이터로 만들기 위해 여러 원천 API를 함께 수집한다.

처음에는 공고 목록을 먼저 저장하고, 저장된 공고별로 후속 API를 하나씩 호출하는 방식이 이해하기 쉬워 보였다.

예:

```text
공고 A 저장
-> A의 면허제한 API 호출

공고 B 저장
-> B의 면허제한 API 호출

공고 C 저장
-> C의 면허제한 API 호출
```

이 방식은 특정 공고 하나를 다시 확인하거나 운영자가 수동 재처리할 때는 유용하다.

하지만 주수집과 과거 데이터 백필에는 문제가 있다.

- 공고 수만큼 API 호출이 늘어난다.
- 과거 기간을 넓게 다시 수집하면 호출 수가 빠르게 커진다.
- 후속 API 응답에 row가 없을 때, 아직 수집하지 않은 것인지, 실패한 것인지, 정말 데이터가 없는 것인지 구분하기 어렵다.
- 면허제한, 참가가능지역, 기초금액처럼 여러 보강 API가 붙을수록 공고별 단건 호출 흐름이 복잡해진다.

나라장터 보강 API 중 일부는 공고번호 기반 단건 조회뿐 아니라 `inqryBgnDt`, `inqryEndDt`, `pageNo`, `numOfRows` 같은 기간 window 기반 조회를 제공한다.

따라서 Mate의 주수집은 공고 하나씩 후속 API를 호출하는 방식보다, 일정 시간 범위 window를 기준으로 한 번에 수집하는 방식이 더 적합하다.

## 결정

대량 주수집과 백필은 window 기반으로 처리한다.

공고별 단건 수집은 repair, debug, 운영자 수동 재처리 용도로 남긴다.

Mate의 표준 수집 단위는 `collection run`이다.

`collection run`은 Airflow가 담당한 한 번의 수집 묶음이다.

예:

```text
collection run
-> window: 2026-07-07 10:00 ~ 10:29
-> operation 1: 공고 목록 수집
-> operation 2: 면허제한 수집
-> operation 3: 참가가능지역 수집
-> operation 4: 기초금액 수집
-> later: 첨부파일
```

각 원천 API 작업은 `operation`으로 본다.

예:

| operation | 의미 |
|---|---|
| `BID_NOTICE_LIST` | 공고 목록 수집 |
| `LICENSE_LIMIT` | 공고별 면허/업종 제한 수집 |
| `PARTICIPATION_REGION` | 참가가능지역 수집 |
| `BASE_AMOUNT` | 기초금액/예정가격 관련 정보 수집 |
| `ATTACHMENT` | 첨부파일 수집 |

Airflow는 각 operation의 모든 page 원본을 backend에 전달한 뒤 비동기 처리 상태를 확인한다. 모든 Job이 terminal 상태이고 전체 실패 Job이 없을 때 `operation complete`를 호출한다.

`operation complete`는 "이 원천 API 작업의 모든 page를 끝까지 조회했고 backend 처리 결과도 확정됐다"는 선언이다.

## 흐름

주수집 흐름은 다음과 같다.

```mermaid
sequenceDiagram
    participant A as Airflow
    participant N as 나라장터
    participant B as mate-backend

    A->>B: collection run 생성
    A->>N: 공고 목록 API window 조회
    A->>B: 공고 목록 원문 JSON 저장 요청
    B-->>A: 원본과 공통 Job 접수
    B->>B: worker가 공고 기본 정보 비동기 정규화
    A->>B: BID_NOTICE_LIST readiness 확인
    A->>B: BID_NOTICE_LIST operation complete

    A->>N: 면허제한 API 같은 window 조회
    A->>B: 면허제한 원문 JSON 저장 요청
    B-->>A: 원본과 공통 Job 접수
    B->>B: worker가 면허제한과 공고-업종 색인 비동기 정규화
    A->>B: LICENSE_LIMIT readiness 확인
    A->>B: LICENSE_LIMIT operation complete
    B->>B: row 없는 공고를 NO_ROWS로 확정
```

여기서 중요한 점은 원문 JSON 저장과 operation complete의 역할이 다르다는 것이다.

| 구분 | 의미 |
|---|---|
| 원문 JSON 저장 | 특정 API page 응답을 backend에 보존했다는 뜻 |
| readiness 확인 | 전달한 모든 page의 backend 처리가 끝났는지 확인하는 단계 |
| operation complete | 모든 page 수집과 backend 처리가 끝났다는 선언 |

원문 JSON 저장만으로는 "응답에 없던 공고"를 판단할 수 없다.

operation complete가 있어야 backend가 이번 run의 기준 공고 목록과 후속 API 응답을 비교할 수 있다.

## 통합 보강 응답의 처리 범위

나라장터의 일부 보강 API는 기간으로 조회할 때 공사, 물품, 용역 공고를 함께 반환할 수 있다. 요청에 공사만 지정하는 조건이 없기 때문에, 공사 공고만 수집하는 collection run에도 다른 업무 공고 row가 섞일 수 있다.

이때 backend는 `bsnsDivNm=공사` 같은 업무 종류 고정 조건으로 원문을 잘라내지 않는다. 처리 기준은 이번 collection run의 공고 목록인 `nara_collection_run_notices`다.

```text
이번 run 공고: A, B, C
보강 API 응답: A, B, D, E

A, B -> 이번 run 대상이므로 정규화
D, E -> 이번 run 밖이므로 원문에만 보존하고 정규화에서 제외
C    -> operation complete 후 응답 row 없음(NO_ROWS)으로 확정
```

run 밖의 정상 item은 처리 실패가 아니다. 도메인 row와 failure row를 만들지 않으며, source payload의 원문 JSON에는 그대로 보존한다.

공고번호·차수 누락처럼 run 소속 여부를 판별할 수 없는 원본 형식 오류는 기존 item failure 정책을 유지한다. 응답 envelope 전체가 잘못된 경우에는 source payload 전체 실패로 기록한다.

이 규칙을 사용하면 나중에 물품·용역 공고 수집을 추가하더라도 보강 처리 기준을 바꿀 필요가 없다. 해당 업무 공고를 같은 collection run의 공고 목록에 포함하기만 하면 된다.

## 공고가 없는 빈 Collection Run

수집 window에 신규 공고가 0건인 것은 정상적인 실행 결과다. 다만 `nara_collection_run_notices`가 비어 있다는 사실만으로는 실제 공고가 없었던 것인지, 공고 목록 원문 처리에 실패한 것인지 구분할 수 없다.

따라서 `BID_NOTICE_LIST`를 0건으로 완료하려면 이번 run에 연결된 공고 목록 source payload가 존재하고, 모든 payload가 정상 처리됐으며, 원본 item 수의 합계가 0이어야 한다.

면허제한과 참가가능지역은 다르게 처리한다. 공고 목록이 정상적으로 0건 확정됐다면 보강할 대상이 없으므로 source payload 없이도 각 operation을 0건 `COMPLETED`로 완료할 수 있다.

backend가 공고 목록 완료 시 나머지 operation을 자동 완료하지는 않는다. Airflow는 외부 보강 API 호출을 생략할 수 있지만, 등록된 operation의 complete API는 각각 명시적으로 호출한다.

```text
BID_NOTICE_LIST complete       -> 성공한 빈 목록 원문 필요
LICENSE_LIMIT complete         -> 공고 0건이면 원문 없이 완료 가능
PARTICIPATION_REGION complete  -> 공고 0건이면 원문 없이 완료 가능
모든 operation complete        -> collection run COMPLETED
```

공고 0건인 run에 면허제한 또는 참가가능지역 Job이 존재하는 상태는 정상적인 빈 실행이 아니다. 호출 순서가 꼬였거나 잘못된 원문이 접수된 모순 상태이므로 readiness와 complete 모두 내부 불변식 오류로 거부한다. 원본과 Job 이력은 보존하지만 정상 완료로 숨기지 않는다.

## 기초금액이 현재 Run 공고 범위를 사용하지 않는 이유

기초금액은 같은 Collection Run과 공통 Job 운영 원칙을 사용하지만, 공고 연결 범위는 면허제한·참가가능지역과 다르다.

```text
면허제한 / 참가가능지역
-> 현재 Run에서 수집한 공고 A, B, C만 정규화

기초금액 / A
-> bidNtceNo + bidNtceOrd로 전체 활성 공고에서 연결
```

기초금액은 공고 등록보다 늦게 공개될 수 있다. 현재 Run에서 새로 발견한 공고뿐 아니라 이전 Run에서 저장한 공고를 10분 또는 하루 간격으로 다시 확인해야 한다. 따라서 `collectionRunId`를 공고 필터로 사용하면 정상적인 과거 공고 보완 데이터를 버리게 된다.

`collectionRunId` 자체를 제거하지는 않는다.

- 원문과 공통 Job이 어느 실행에서 생성됐는지 추적한다.
- BASE_AMOUNT readiness와 operation complete를 집계한다.
- 수집 실패 시 Run과 후속 operation을 닫는다.

즉 기초금액에서는 **실행 추적 범위와 공고 연결 범위를 분리**한다. 이 예외는 기존 LICENSE_LIMIT/PARTICIPATION_REGION의 Run 범위 정책을 변경하지 않는다.

기초금액 WINDOW 수집, 단건 재확인과 A 전용 복구의 backend 계약은 구현됐다. 실제 Airflow DAG 연결과 실행 주기는 MAT-42 범위이므로 이 ADR에서는 현재 운영 완료 상태로 간주하지 않는다.

## 예시

Airflow가 10:00~10:29 window를 수집했다고 하자.

공고 목록 API 결과:

```text
A
B
C
D
```

면허제한 API 결과:

```text
A의 면허제한 row
C의 면허제한 row
```

이때 backend는 면허제한 API 응답만 보고 B와 D를 판단할 수 없다.

가능성이 여러 가지이기 때문이다.

- 아직 면허제한 API를 다 호출하지 않았다.
- 일부 page 수집이 실패했다.
- 면허제한 API에는 정말 B와 D row가 없다.

Airflow가 `LICENSE_LIMIT` operation complete를 호출하면 backend는 다음처럼 확정할 수 있다.

```text
A -> LICENSE_LIMIT / HAS_ROWS
B -> LICENSE_LIMIT / NO_ROWS
C -> LICENSE_LIMIT / HAS_ROWS
D -> LICENSE_LIMIT / NO_ROWS
```

`NO_ROWS`는 "법적으로 면허제한이 없다"는 최종 판단이 아니다.

정확한 의미는 다음이다.

```text
이번 collection run의 LICENSE_LIMIT operation을 끝까지 조회했지만,
나라장터 응답 안에는 이 공고의 면허제한 row가 없었다.
```

이 구분이 있어야 운영자가 나중에 실패, 미수집, row 없음 상태를 구분할 수 있다.

## Airflow와 backend 책임

Airflow의 책임:

- 수집 window 결정
- 나라장터 API 호출
- pagination 처리
- retry/backfill 실행
- backend에 원문 JSON 전달
- operation complete 호출

backend의 책임:

- collection run 저장
- 원문 JSON 보존
- 도메인 정규화
- 공고별 보강 상태 확정
- 실패 item 기록
- 사용자 API와 추천 API가 사용할 조회 모델 제공

Airflow는 Mate application schema에 직접 쓰지 않는다.

backend를 통해 저장해야 DB 스키마 소유권, 도메인 정규화 규칙, 테스트 기준이 한 곳에 모인다.

## 단건 수집의 위치

공고별 단건 수집은 버리지 않는다.

다만 주수집의 기본 경로로 보지 않는다.

단건 수집은 다음 상황에서 사용한다.

- 운영자가 특정 공고를 다시 수집하는 경우
- 실패한 공고 하나를 수동으로 복구하는 경우
- 개발자가 나라장터 응답을 디버깅하는 경우
- repair DAG가 backend의 재처리 요청을 claim해서 처리하는 경우

즉:

```text
주수집 / 백필 -> window 기반
수동 복구 / 디버깅 -> 공고별 단건 기반
```

## 적용 범위

공고 목록, 면허제한, 참가가능지역과 기초금액은 같은 collection run, 공통 Job과 readiness 원칙을 사용한다. 첨부파일 메타데이터·다운로드와 AI 파싱 결과도 이 패턴으로 확장한다.

각 operation의 세부 도메인 해석은 별도 domain 문서에서 다룬다.

이 ADR은 "어떤 수집 운영 패턴을 표준으로 삼을지"를 결정한다.

## 결과

좋아지는 점:

- 대량 수집과 백필에서 API 호출 수를 줄일 수 있다.
- Airflow UI에서 수집 단계가 operation 단위로 보인다.
- backend가 row 없음 상태를 명확히 확정할 수 있다.
- 면허제한, 참가가능지역, 기초금액이 같은 운영 모델을 공유한다.
- repair/debug용 단건 수집과 주수집 경로가 분리된다.

감수하는 점:

- backend에 collection run과 operation 상태 관리가 필요하다.
- Airflow는 원문 payload 저장뿐 아니라 operation complete도 호출해야 한다.
- `NO_ROWS` 같은 상태는 "원천 API 응답 기준의 수집 상태"이지, 법적/업무적 최종 해석이 아님을 문서와 UI에서 분명히 해야 한다.

## 관련 문서

- [Airflow 데이터 파이프라인](../architecture/data-pipeline-airflow.md)
- [Source Payload 정책](../architecture/source-payload-policy.md)
- [ADR-0001 Airflow를 수집 경로로 사용](ADR-0001-use-airflow-for-collection.md)
- [ADR-0003 Source Payload 부분 성공 처리](ADR-0003-source-payload-partial-success.md)
- [공고 기초금액과 A값 도메인](../domain/bid-notice-base-amount.md)
- [기초금액 비동기 처리와 운영 흐름](../architecture/base-amount-processing.md)

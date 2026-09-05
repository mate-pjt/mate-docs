# ADR-0006 Backend 소유 비동기 Source Payload 처리 Job 사용

## 상태

Accepted

이 결정은 [ADR-0001](ADR-0001-use-airflow-for-collection.md)의 초기 구상 중 Airflow가 원본 저장 뒤 별도 process API를 호출한다는 부분을 대체한다. Airflow가 주 수집 경로라는 결정은 유지한다.

## 맥락과 문제

**Source Payload**는 나라장터 API에서 받은 원본 JSON 응답이다. Backend는 원본을 먼저 보존한 뒤 공고, 면허제한, 참가가능지역과 금액 같은 서비스 데이터로 정규화한다. **정규화**는 외부 형식의 값을 검증하고 Mate의 도메인 테이블 구조로 바꾸는 작업이다.

정규화는 JSON 파싱, 공고 연결, 여러 테이블 갱신과 실패 item 기록을 포함하므로 원본 접수 HTTP 요청보다 오래 걸릴 수 있다. 처리 도중 Backend가 재시작되거나 메모리 대기열이 가득 차도 이미 접수한 원본을 잃어서는 안 된다. 여러 Backend 인스턴스가 같은 작업을 동시에 발견했을 때 중복 결과를 쓰는 문제도 막아야 한다.

원본 종류마다 자체 상태 컬럼, 재시도 시각과 복구 스케줄러를 만들면 같은 실행 규칙이 여러 테이블에 반복되고 조금씩 달라진다. 반대로 모든 원본 JSON을 하나의 공통 테이블에 합치면 도메인별 제약, 관계와 보존 정책이 약해진다.

## 검토한 대안

### Ingest HTTP 요청에서 동기 처리

접수 응답이 곧 처리 완료라는 단순한 계약을 만들 수 있다. 그러나 긴 transaction과 HTTP timeout 위험이 커지고, 외부 호출 재시도가 이미 저장된 원본의 정규화를 다시 실행하는 문제와 섞인다.

### Airflow가 별도 process API를 호출

Airflow 화면에 처리 시작 단계를 직접 표시할 수 있다. 대신 Airflow가 Backend 내부 처리 방식과 원본 종류별 process endpoint를 알아야 하며, Backend 재시작 뒤 남은 작업의 복구도 외부 오케스트레이터에 의존한다.

### 원본 테이블마다 비동기 상태를 관리

각 도메인에 맞춘 구현은 쉽지만 처리권 선점, 재시도, readiness와 복구 코드가 반복된다.

### 공통 Processing Job과 도메인별 원본을 분리

실행 제어를 공통화하면서 원본 증거와 도메인 제약은 각 원본 테이블에 유지할 수 있다. 대신 Job과 원본의 1:1 정합성, 공통 상태 전이와 종류별 handler 등록을 엄격히 관리해야 한다.

## 결정

Backend가 Source Payload의 비동기 처리 시작, 작업권, 재시도, 완료 상태와 복구를 소유한다. Airflow는 process API를 호출하지 않는다.

### 접수와 실행을 분리

Ingest DB transaction에서 공통 processing Job과 도메인별 Source Payload를 함께 저장한다. **Transaction**은 관련 변경을 모두 성공시키거나 모두 취소하는 저장 단위다. 둘 중 하나가 실패하면 모든 변경을 취소한다. 신규 접수가 commit된 뒤에만 이벤트가 작은 `jobId`를 Backend의 제한된 크기 실행 대기열에 제출한다. 원본 JSON 자체를 메모리 대기열에 복제하지 않는다.

이 대기열은 빠른 실행 경로일 뿐 내구성 있는 기록이 아니다. **내구성**은 프로세스가 재시작돼도 상태가 DB에 남는 성질이다. 대기열 제출이 거부되거나 Backend가 재시작되면 복구 스케줄러가 DB에 남은 Job을 다시 제출한다.

### DB에서 처리권을 선점

Worker는 실행 직전에 조건부 DB 갱신으로 Job을 선점한다. 선점에 성공한 한 worker만 `PROCESSING` 상태와 무작위 processing token을 얻는다.

Processing token은 오래된 worker가 뒤늦게 결과를 덮어쓰지 못하게 하는 **fencing 값**, 즉 현재 작업권의 세대를 구분하는 값이다. 제한 시간을 넘긴 뒤 다른 worker가 새 token으로 작업을 선점하면 이전 worker의 완료 갱신은 DB 조건을 통과하지 못한다.

공통 상태는 다음 의미를 갖는다.

| 상태 | 의미 |
|---|---|
| `RECEIVED` | Job과 원본 접수가 commit됨 |
| `PROCESSING` | 한 worker가 token으로 처리권을 가짐 |
| `RETRY_WAIT` | 일시 오류 뒤 다음 시도 시각을 기다림 |
| `PROCESSED` | 실패 item 없이 처리 또는 의도적 제외를 완료함 |
| `PARTIALLY_PROCESSED` | 정상 item과 실패 item이 함께 있음 |
| `FAILED` | 정상 반영 없이 실패했거나 허용한 재시도를 소진함 |

### 계산과 최종 저장의 transaction을 나눔

Worker는 원본 조회, JSON 파싱과 도메인 계산 동안 긴 DB transaction을 열어 두지 않는다. 결과를 확정할 때 짧은 transaction을 열어 현재 Job과 token을 다시 확인하고 다음을 함께 commit한다.

- 도메인 결과 upsert. **Upsert**는 같은 식별자의 row가 없으면 추가하고 있으면 갱신하는 저장 방식이다.
- 원본 item별 실패 기록
- 성공·실패·범위 밖 제외 건수
- Job의 terminal 상태

결과와 Job 완료 상태가 같은 transaction에 있으므로 둘 중 하나만 성공한 상태를 만들지 않는다.

### Readiness는 공통 Job에서 집계

Collection run의 readiness는 run ID와 operation이 같은 공통 Job을 집계한다. Airflow는 처리 중 Job이 없어질 때까지 기다리고, 전체 실패 Job이 있으면 operation을 성공으로 완료하지 않는다. Readiness는 조회 시점의 사본이므로 Backend는 실제 complete 요청 안에서 조건을 다시 검사한다.

원본 JSON은 계속 도메인별 Source Payload 테이블에 둔다. 공통 Job은 실행 상태와 처리 건수만 가지며, 어떤 handler가 원본을 해석할지는 payload type으로 선택한다.

## 결과와 트레이드오프

좋아지는 점:

- 이미 commit된 원본 처리는 Airflow 재실행이나 Backend 프로세스 생존에만 의존하지 않는다.
- 여러 Backend 인스턴스가 같은 Job을 발견해도 DB 선점과 token으로 한 worker의 결과만 확정한다.
- 새 원본 종류가 공통 상태, 재시도, 복구와 readiness 구현을 재사용할 수 있다.
- Source Payload는 원본 증거, processing Job은 실행 장부라는 책임이 분명해진다.
- Ingest API는 긴 정규화를 기다리지 않고 안전한 접수 결과를 반환할 수 있다.

감수하는 점:

- 접수 성공과 처리 완료가 분리되므로 호출자는 readiness를 이해해야 한다.
- DB Job, bounded queue, 복구 scheduler와 종류별 처리기 목록을 함께 운영해야 한다. **Bounded queue**는 쌓을 수 있는 작업 수에 상한이 있는 메모리 대기열이다.
- 일시 오류와 영구 데이터 오류를 구분하고 payload 종류별 timeout·최대 시도 정책을 관리해야 한다.
- 파싱 단계와 최종 transaction 사이에 시간이 있으므로 token을 모든 최종 갱신 조건에 일관되게 적용해야 한다.

## 검증과 근거

- 현재 공고 목록, 면허제한, 참가가능지역, 기초금액, 구매품목과 개찰·낙찰 결과 원본 처리가 공통 Job 상태와 payload type을 사용한다.
- Ingest 서비스와 테스트는 Job과 원본의 원자적 저장, request key 중복 접수, commit 이후 제출과 완료 operation의 신규 접수 거부를 검증한다.
- 선점·복구 테스트는 처리 가능한 상태만 조건부로 선점하고, stale `PROCESSING` Job과 재시도 대기 Job을 다시 제출하며, 최대 시도를 소진한 Job을 실패로 닫는지 확인한다.
- 완료 처리 테스트는 현재 processing token을 가진 worker만 도메인 결과와 최종 상태를 함께 확정할 수 있는지 확인한다.
- Readiness 테스트는 pending, 부분 성공, 전체 실패, item 수 불변식과 complete 시점의 재검사를 독립적으로 검증한다.

## 관련 문서

- [Source payload 처리](../runtime/collection/source-payload-processing.md)
- [Source payload 복구와 readiness](../runtime/collection/recovery-and-readiness.md)
- [ADR-0001 Airflow를 주 수집 오케스트레이터로 사용](ADR-0001-use-airflow-for-collection.md)
- [ADR-0005 Window 기반 수집과 Collection Run 사용](ADR-0005-window-collection-run-pattern.md)

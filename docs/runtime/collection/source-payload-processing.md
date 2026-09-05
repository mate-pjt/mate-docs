# Source payload 처리

## 이 문서의 목적

이 문서는 외부 API 응답을 받은 뒤 서비스 데이터로 바꾸기까지의 공통 runtime 계약을 설명한다.

`runtime`은 애플리케이션이 실제로 실행되는 동안 지켜야 하는 동작 규칙을 뜻한다.
여기서는 특정 API의 필드 해석보다 다음 공통 질문에 집중한다.

- 원문과 처리 작업은 어떻게 함께 접수되는가?
- 여러 서버가 같은 작업을 실행해도 왜 결과가 겹치지 않는가?
- 긴 계산 중에는 왜 DB transaction을 열어 두지 않는가?
- item 성공, 실패, 제외는 어떤 최종 상태가 되는가?
- 같은 요청이나 같은 작업이 다시 와도 왜 결과가 중복되지 않는가?
장애 복구와 수집 작업 완료 판단은 [복구와 readiness](recovery-and-readiness.md)에서 이어서 설명한다.

## 먼저 알아둘 말

`source payload`는 외부 API에서 받은 원문 응답 한 묶음이다.
보통 한 번의 API 호출과 한 페이지의 JSON이 source payload 하나가 된다.

`normalization`은 원문 JSON을 검색, 필터, 추천에 쓰기 좋은 도메인 행으로 바꾸는 과정이다.

`item`은 한 source payload 안에 들어 있는 개별 데이터 한 건이다.

`processing Job`은 원문을 처리하는 실행 상태를 기록하는 공통 장부다.

`worker`는 queue에서 Job을 꺼내 실제 파싱과 저장을 수행하는 실행 단위다.

`transaction`은 여러 DB 변경을 전부 성공시키거나 전부 취소하는 한 묶음이다.

`commit`은 transaction의 변경을 확정하는 일이고, `rollback`은 전부 취소하는 일이다.

`idempotency`, 즉 멱등성은 같은 요청을 여러 번 실행해도 최초 한 번과 같은 결과를 유지하는 성질이다.

## 저장 책임을 나누는 방식

원문, 실행 상태, 서비스 결과는 서로 다른 책임을 가진다.

```text
공통 processing Job
  처리 종류, request key, 상태, 처리권, 시도 횟수, 결과 건수
도메인별 source payload
  호출 종류, 요청 조건, 원문 JSON, 수집 시각
도메인 결과와 failure evidence
  서비스가 읽는 결과 행, 실패 item의 원문과 오류 이유
```

`evidence`는 나중에 무엇이 들어왔고 왜 반영되지 않았는지 확인할 수 있는 증거 데이터다.
공통 Job에는 큰 JSON을 넣지 않는다.
원문은 API 성격에 맞는 도메인별 source payload table에 둔다.
이렇게 하면 원문의 서로 다른 제약과 보존 방식을 유지하면서도 선점, 재시도, 복구 규칙은 공통으로 사용할 수 있다.
Job과 도메인 source payload는 한 API 응답을 기준으로 1:1로 연결한다.
한 응답을 여러 Job으로 나누거나 여러 응답을 한 Job에 합치지 않는다.

## 전체 처리 순서

```mermaid
sequenceDiagram
    participant C as Collector
    participant B as Backend
    participant D as Database
    participant Q as Bounded queue
    participant W as Worker

    C->>B: 원문 ingest 요청
    B->>D: BEGIN
    B->>D: Job insert-if-absent
    B->>D: 신규이면 source payload 저장
    B->>D: COMMIT
    D-->>B: Job과 원문 함께 확정
    B-->>C: 접수 결과
    B->>Q: AFTER_COMMIT event로 jobId 제출
    Q->>W: 실행 순서가 된 jobId 전달
    W->>D: 조건부 claim과 새 token 저장
    W->>W: 원문 파싱과 도메인 계산
    W->>D: token 재검증, 결과와 최종 상태 commit
```
Collector는 외부 API를 호출하고 원문을 전달하는 쪽이다.
정규화를 직접 시작하는 별도 process 요청은 보내지 않는다.
Backend가 안전한 접수를 마친 뒤 스스로 비동기 처리를 시작한다.

`비동기`는 접수 HTTP 응답과 실제 정규화 완료가 서로 다른 시점에 일어난다는 뜻이다.
따라서 접수 성공은 원문 처리가 끝났다는 뜻이 아니다.

## 원문 접수는 원자적이다

Job과 source payload 저장은 같은 짧은 transaction에서 수행한다.

`원자적`이라는 말은 둘이 함께 성공하거나 함께 실패한다는 뜻이다.

```text
Job 저장 성공 + 원문 저장 성공 -> commit
Job 저장 성공 + 원문 저장 실패 -> 둘 다 rollback
```
Job만 있고 원문이 없는 상태를 정상 접수 결과로 만들지 않는다.
DB의 foreign key는 source payload가 존재하지 않는 Job을 참조하지 못하게 한다.

`foreign key`는 한 table의 값이 다른 table의 실제 행을 가리키도록 강제하는 DB 규칙이다.
source payload의 `processing_job_id`에는 unique 규칙도 둔다.

`unique`는 같은 값이 두 행에 중복 저장되지 못하게 하는 규칙이다.

## 중복 접수는 최초 원문을 보존한다

각 논리 요청에는 `request_key`라는 고유 식별자를 사용한다.
새 요청은 Job을 `insert-if-absent` 방식으로 저장한다.
이는 key가 없을 때만 insert하고 이미 있으면 기존 행을 반환하는 방식이다.
동시에 같은 key가 들어와도 DB의 unique 규칙이 Job을 한 건만 남긴다.
기존 Job을 반환할 때는 연결된 source payload와 요청 문맥이 같은지도 검증한다.
같은 key로 내용이 달라진 원문이 와도 최초 원문을 덮어쓰지 않는다.
삭제된 Job의 key도 새 요청에 재사용하지 않는다.
이 규칙은 과거 증거와 새 요청이 같은 identity로 섞이는 일을 막는다.

`identity`는 시스템에서 같은 대상을 같은 대상으로 알아보게 하는 식별 기준이다.
신규 접수에만 처리 event를 발행하고, 중복 접수에는 event를 다시 발행하지 않는다.

## commit 뒤에만 worker를 깨운다

처리 event는 transaction 안에서 발행하되 `AFTER_COMMIT` 시점에 전달한다.

`AFTER_COMMIT`은 DB 변경이 확정된 뒤에만 listener가 실행된다는 뜻이다.
저장이 rollback되면 worker 제출도 일어나지 않는다.
그래서 worker가 아직 존재하지 않는 원문을 먼저 읽는 순서 역전을 피한다.
queue에는 원문 JSON이 아니라 작은 `jobId`만 넣는다.
worker는 jobId로 DB에서 현재 상태와 원문을 다시 읽는다.
DB가 실행의 기준이고 queue는 실행 기회를 전달하는 신호에 가깝다.

## bounded queue로 부하를 제한한다

`queue`는 바로 실행하지 못한 작업이 순서를 기다리는 메모리 대기열이다.

`bounded`는 대기열 크기에 상한이 있다는 뜻이다.
현재 기본 설정은 worker 4개와 queue 100칸이며 환경 설정으로 바꿀 수 있다.
상한을 두면 원문이 한꺼번에 들어왔을 때 메모리 사용과 DB 동시 요청이 끝없이 늘지 않는다.
queue에서 기다리는 jobId는 DB connection을 점유하지 않는다.

`DB connection`은 애플리케이션이 DB에 질의를 보내기 위해 빌리는 통신 자원이다.
queue가 가득 차 제출이 거부돼도 Job을 실패로 바꾸지 않는다.
이미 DB에 `RECEIVED`로 안전하게 남아 있으므로 복구 scheduler가 나중에 다시 제출한다.

## DB가 처리권을 선점한다

여러 서버가 같은 jobId를 queue에 올릴 수 있으므로 메모리 lock만으로는 충분하지 않다.

`claim`, 즉 선점은 한 worker가 지금 이 Job을 처리할 권리를 DB에서 얻는 일이다.
worker는 상태, 재시도 시각, 처리 시작 시각, 최대 시도 횟수를 조건으로 둔 UPDATE를 실행한다.

```text
UPDATE 조건을 만족하고 행을 돌려받음 -> 이 worker만 처리
조건 불일치로 행을 돌려받지 못함 -> 아무 작업 없이 종료
```
이 방식을 `conditional DB claim`, 즉 조건부 DB 선점이라고 한다.
동시에 두 worker가 시도해도 DB가 변경 순서를 직렬화하고 조건을 다시 검사한다.

`직렬화`는 동시에 시작한 변경도 DB 안에서는 충돌하지 않게 순서를 정해 처리한다는 뜻이다.

## processing token이 오래된 worker를 막는다

선점에 성공할 때마다 새로운 임의의 `processing_token`을 저장한다.
token은 현재 처리권의 소유자를 나타내는 일회성 표식이다.
서버 A가 멈춘 사이 제한 시간이 지나 서버 B가 새 token으로 다시 선점할 수 있다.
이후 A가 늦게 돌아와도 자신의 옛 token으로는 결과를 확정할 수 없다.
이 방식을 `fencing`, 즉 울타리 치기라고 한다.
오래된 실행이 최신 실행의 결과를 덮어쓰지 못하게 논리적인 울타리를 세우는 것이다.

## 계산과 저장 transaction을 분리한다

선점 뒤 worker는 다음 작업을 transaction 밖에서 수행한다.

- source payload 조회
- JSON envelope와 item 파싱
- 도메인 규칙 계산
- 저장할 정상 결과, 실패 evidence, 제외 목록 준비

`envelope`는 실제 item을 감싸는 응답 code, body, items 같은 바깥 JSON 구조다.
JSON 파싱이나 이름 매칭은 오래 걸릴 수 있다.
그동안 transaction을 열어 두면 DB connection과 row lock을 오래 점유한다.

`row lock`은 다른 transaction이 같은 DB 행을 동시에 바꾸지 못하게 잠그는 장치다.
계산이 끝나면 별도의 짧은 transaction에서 결과를 확정한다.

```text
BEGIN
Job id와 processing token으로 현재 처리권 확인 및 row lock
도메인 결과 upsert
item failure upsert
Job의 최종 상태와 count 갱신
COMMIT
```

`upsert`는 같은 식별자의 행이 없으면 insert하고 있으면 규칙에 따라 update하는 저장 방식이다.
결과 행, failure evidence, Job 최종 상태는 같은 transaction에서 확정한다.
따라서 결과만 저장되고 Job은 처리 중으로 남거나, Job만 완료되고 결과가 없는 상태를 만들지 않는다.

## 모든 item은 세 분류 중 하나가 된다

처리를 끝낸 payload의 item은 다음 셋 중 하나로 설명한다.

- 성공: 도메인 결과로 정상 반영했거나 멱등한 no-op으로 처리했다.
- 실패: item 자체의 누락이나 형식 오류를 evidence로 기록했다.
- 제외: 원문에는 있지만 현재 Job의 연결 범위 밖이라 의도적으로 건너뛰었다.

`no-op`은 실행은 성공했지만 최신 값이 이미 있어 DB 내용을 바꿀 필요가 없는 경우다.
완료된 정상·부분 성공 Job은 다음 등식을 만족해야 한다.

```text
item_count = succeeded_item_count + failed_item_count + excluded_item_count
```
정상적인 데이터 없음 응답은 item 수가 0인 성공이다.
원문은 보존하고 모든 count를 0으로 둔 `PROCESSED`로 끝낸다.

## 상태와 최종 판정

`terminal state`는 더 이상 자동 처리 중이 아닌 최종 상태를 뜻한다.

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: Job과 원문 commit
    RECEIVED --> PROCESSING: 조건부 claim
    RETRY_WAIT --> PROCESSING: next_retry_at 도달 후 claim
    PROCESSING --> PROCESSING: stale lease를 새 token으로 재선점
    PROCESSING --> RETRY_WAIT: 재시도 가능한 시스템 오류
    PROCESSING --> PROCESSED: 실패 item 없음
    PROCESSING --> PARTIALLY_PROCESSED: 처리 완료, item 오류 있음
    PROCESSING --> FAILED: 페이지 영구 오류 또는 시도 소진
    PROCESSED --> [*]
    PARTIALLY_PROCESSED --> [*]
    FAILED --> [*]
```

| 상태 | 뜻 |
|---|---|
| `RECEIVED` | Job과 원문이 저장됐고 아직 처리권을 가져가지 않았다. |
| `PROCESSING` | token을 가진 worker가 처리 중이다. |
| `RETRY_WAIT` | 일시 오류 뒤 `next_retry_at`까지 기다린다. |
| `PROCESSED` | 모든 item을 실패 없이 성공 또는 제외로 분류했다. |
| `PARTIALLY_PROCESSED` | 원문 처리는 끝났고 item failure evidence가 있다. |
| `FAILED` | 페이지를 신뢰 가능한 item 결과로 확정하지 못했거나 재시도를 소진했다. |
일반적으로 실패 item이 0이면 `PROCESSED`다.
성공 item과 실패 item이 함께 있으면 `PARTIALLY_PROCESSED`다.
실패 item은 있지만 성공 item이 하나도 없으면 `FAILED`다.
단, `PURCHASE_ITEM`은 원문 페이지를 끝까지 해석하고 모든 item failure를 보존했다면 성공 item이 0이어도 `PARTIALLY_PROCESSED`다.
이 예외는 페이지 처리 완료와 이후 target 단위 결과 판정을 분리하기 위한 것이다.
깨진 envelope처럼 item 분류 자체를 신뢰할 수 없는 경우에는 이 예외를 적용하지 않고 `FAILED`다.

## 여러 층의 멱등성이 함께 작동한다

한 가지 unique key만으로 전체 중복을 막는 것이 아니다.

- 접수: `request_key` unique와 insert-if-absent가 Job 중복을 막는다.
- 원문 연결: `processing_job_id` unique가 Job당 원문 하나를 보장한다.
- 실행: 조건부 claim이 동시에 실행하는 worker를 하나로 제한한다.
- 완료: processing token fencing이 오래된 worker의 쓰기를 막는다.
- 결과: 도메인 key 기반 upsert가 같은 결과 행의 중복을 막는다.
- failure: source payload와 item index 같은 고유 조합이 같은 오류의 중복을 막는다.
이 조합 덕분에 event 중복, scheduler 재제출, 서버 재시작이 있어도 안전하게 같은 Job을 다시 시도할 수 있다.

## 반드시 유지할 불변식

`불변식`은 어느 실행 순서에서도 항상 참이어야 하는 규칙이다.

- Job과 source payload는 함께 commit된다.
- 같은 request key는 같은 논리 요청만 가리킨다.
- source payload 하나는 processing Job 하나에만 연결된다.
- `PROCESSING`만 token과 처리 시작 시각을 가진다.
- `RETRY_WAIT`만 다음 재시도 시각을 가진다.
- 현재 token을 가진 worker만 결과를 확정한다.
- 정상·부분 성공의 item 수는 성공, 실패, 제외 합계와 같다.
- 결과와 최종 Job 상태는 같은 transaction에서 확정된다.
이 규칙을 변경할 때는 동시 접수, 동시 claim, stale token, 결과 rollback, queue 거부를 함께 검증해야 한다.

## 관련 문서

- [복구와 readiness](recovery-and-readiness.md)
- [Backend가 원문 처리 비동기를 소유하는 결정](../../decisions/ADR-0006-backend-owned-async-source-payload-processing.md)
- [부분 성공을 보존하는 결정](../../decisions/ADR-0003-source-payload-partial-success.md)

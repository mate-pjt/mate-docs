# Source payload 복구와 readiness

## 이 문서의 목적

이 문서는 source payload 처리 도중 오류나 서버 종료가 생겼을 때 runtime이 어떻게 회복하고, 수집 작업을 끝내도 되는지 어떻게 판단하는지 설명한다.
정상 접수, DB 선점, token fencing과 결과 확정은 [source payload 처리](source-payload-processing.md)에서 먼저 설명한다.
Airflow에서 수집 실패를 Backend에 전달하지 못한 경우에는 [같은 회차의 실패 통지만 복구하기](#같은-회차의-실패-통지만-복구하기)를 따른다.
이 복구는 저장된 원문을 다시 처리하거나 나라장터에서 다시 수집하는 작업과 다르다.
여기서는 다음 질문에 답한다.

- 어떤 실패를 다시 시도하고 어떤 실패를 즉시 끝내는가?
- `RETRY_WAIT`와 stale `PROCESSING`은 어떻게 다시 실행되는가?
- readiness 응답은 무엇을 보장하고 무엇을 보장하지 않는가?
- 부분 성공과 전체 실패는 어느 범위의 판정인가?
- 수집 실패 통지만 다시 보내려면 어떤 회차와 Task를 확인해야 하는가?
- 운영자는 어떤 증거를 보고 어떻게 복구해야 하는가?

## 먼저 알아둘 말

Backend 원문 처리에서 `retry`는 같은 원문을 다시 처리하면 성공할 가능성이 있을 때 재실행하는 것이다.
Airflow 실패 통지의 retry는 같은 회차·operation의 종료 요청을 다시 보내는 것이다.

`permanent failure`는 같은 입력을 그대로 다시 읽어도 성공하지 않을 영구 실패다.

`lease`는 worker가 일정 시간 동안 Job을 처리할 권리다.

`stale`은 처리 시작 뒤 제한 시간이 지났지만 완료되지 않아 lease가 낡았다고 판단하는 상태다.

`scheduler`는 정해진 간격마다 복구 후보를 찾는 백그라운드 실행기다.

`snapshot`은 조회 transaction이 바라본 한 시점의 일관된 DB 모습이다.

`readiness`는 수집 작업의 현재 처리 현황과 완료 판단 가능 여부를 보여주는 읽기 전용 응답이다.

`operator`는 장애를 조사하고 복구를 결정하는 운영 담당자다.

## 오류는 데이터 실패와 시스템 실패로 나눈다

재시도 여부는 예외 이름이 아니라 같은 원문으로 다시 성공할 가능성을 기준으로 정한다.

```mermaid
flowchart TD
    E[처리 중 오류] --> Q{같은 원문을 다시 읽으면<br/>성공할 가능성이 있는가?}
    Q -->|예: DB 일시 장애, lock timeout| T[일시적 시스템 실패]
    T --> R{시도 횟수가 남았는가?}
    R -->|예| W[RETRY_WAIT와 next_retry_at 기록]
    R -->|아니오| F[FAILED로 종료]
    Q -->|아니오| P{개별 item만 잘못됐는가?}
    P -->|예| I[failure evidence 저장 후<br/>부분 성공 또는 전체 item 실패 판정]
    P -->|아니오| B[페이지 또는 envelope 영구 실패로<br/>FAILED 종료]
```
DB 연결 단절, lock timeout처럼 실행 환경이 회복되면 성공할 수 있는 오류는 시스템 실패다.
이 경우 worker는 결과 transaction의 변경을 rollback하고 Job만 별도 짧은 transaction에서 `RETRY_WAIT`로 바꾼다.
필수 필드 누락이나 값 형식 오류처럼 원문 자체의 문제는 데이터 실패다.
개별 item만 잘못됐다면 그 item의 raw JSON과 오류 이유를 failure evidence로 저장한다.
정상 item은 함께 살리고 같은 원문을 자동 재시도하지 않는다.
JSON envelope가 깨졌거나 Job과 원문 연결이 모순되어 페이지 전체를 신뢰할 수 없다면 영구 실패로 즉시 `FAILED` 처리한다.
영구 실패를 반복 실행하지 않는 이유는 성공 가능성 없이 부하와 중복 로그만 늘기 때문이다.

## RETRY_WAIT는 재시도 가능 시각을 가진다

일시적 시스템 실패가 나면 다음 값을 기록한다.

```text
status = RETRY_WAIT
next_retry_at = 실패 시각 + retry delay
error_message = 정제된 오류 요약
processing_token = null
processing_started_at = null
```

`retry delay`는 바로 다시 시도하지 않고 기다리는 시간이다.
현재 기본값은 1분이며 환경 설정으로 바꿀 수 있다.
기본 최대 처리 시도 횟수는 3회다.
선점할 때마다 `processing_attempt_count`가 증가한다.

`next_retry_at` 전에는 scheduler가 jobId를 제출하더라도 DB claim 조건을 통과하지 못한다.
즉, 정확한 재시도 시각은 메모리 timer가 아니라 DB 상태가 결정한다.
마지막 시도에서도 시스템 오류가 나면 Job은 `FAILED` terminal state가 된다.
실패 상태 저장 자체가 잠시 실패하면 scheduler가 최대 시도 소진 후보를 다시 찾아 최종 실패 확정을 시도한다.

## stale PROCESSING은 lease를 회수한다

worker가 처리 중 서버와 함께 종료되면 메모리 queue는 사라지지만 DB에는 다음 정보가 남는다.

```text
status = PROCESSING
processing_token = 종료된 worker의 token
processing_started_at = 마지막 선점 시각
```
처리 시작 시각이 `processing timeout`보다 오래되면 Job을 stale로 본다.
현재 기본 timeout은 5분이며 처리 종류별 정책과 환경 설정으로 바꿀 수 있다.
stale은 실제 worker가 반드시 죽었다는 증명이 아니라 lease가 만료됐다는 판단이다.
새 worker는 조건부 DB claim으로 새 token을 발급받고 시도 횟수를 하나 늘린다.
옛 worker가 뒤늦게 돌아와도 token fencing 때문에 결과를 쓸 수 없다.
따라서 복구를 위해 오래된 프로세스를 강제로 종료해야 정확성이 유지되는 구조가 아니다.

## recovery scheduler가 신호 유실을 메운다

scheduler는 기본 1분 간격으로 payload type별 복구 후보를 제한된 수만큼 조회한다.
현재 기본 batch 크기는 100건이다.

`batch`는 한 번의 조회와 제출에서 다루는 작업 묶음이다.
복구 후보는 다음 세 종류다.

- 아직 queue에서 실행되지 않은 `RECEIVED`
- `next_retry_at`이 지난 `RETRY_WAIT`
- 처리 timeout을 넘긴 stale `PROCESSING`
먼저 최대 시도 횟수를 이미 사용한 후보를 `FAILED`로 확정한다.
그 다음 시도가 남은 후보의 jobId를 bounded queue에 제출한다.
여러 서버의 scheduler가 동시에 전체 후보를 훑는 일을 줄이기 위해 분산 scheduler lock을 사용한다.

`분산 lock`은 여러 애플리케이션 서버 중 한 서버만 같은 주기 작업을 실행하게 돕는 잠금이다.
하지만 정확성은 scheduler lock 하나에 의존하지 않는다.
중복 제출이 생겨도 조건부 DB claim과 processing token이 실제 중복 처리를 막는다.

## queue 거부는 데이터 실패가 아니다

bounded queue가 가득 차면 최초 event나 recovery 제출이 거부될 수 있다.
이는 원문이 잘못됐다는 뜻이 아니라 현재 실행 여유가 없다는 뜻이다.
따라서 Job을 `FAILED`나 `RETRY_WAIT`로 바꾸지 않는다.
최초 제출 전이라면 `RECEIVED`, 이미 stale이면 기존 DB 상태를 그대로 보존한다.
scheduler가 다음 주기에 다시 제출한다.
이 설계에서는 queue가 실행 신호를 잃어도 DB의 Job이 복구 가능한 기준으로 남는다.

## 복구 상태 흐름

```mermaid
stateDiagram-v2
    RECEIVED --> PROCESSING: scheduler 또는 commit event 제출 후 claim
    PROCESSING --> RETRY_WAIT: 일시 오류, 시도 남음
    RETRY_WAIT --> PROCESSING: next_retry_at 이후 claim
    PROCESSING --> PROCESSING: timeout 이후 새 token으로 claim
    PROCESSING --> FAILED: 영구 오류
    PROCESSING --> FAILED: 최대 시도 소진
    RECEIVED --> FAILED: 이미 소진된 복구 후보 확정
    RETRY_WAIT --> FAILED: 이미 소진된 복구 후보 확정
    PROCESSING --> PROCESSED: 오류 없이 분류 완료
    PROCESSING --> PARTIALLY_PROCESSED: item failure evidence와 함께 완료
```
terminal state는 `PROCESSED`, `PARTIALLY_PROCESSED`, `FAILED`다.
terminal state가 되면 공통 scheduler는 그 Job을 자동 재선점하지 않는다.

## readiness가 집계하는 값

readiness API는 수집 실행 ID와 operation을 기준으로 활성 Job을 상태별로 집계한다.

```text
sourcePayloadCount
pendingPayloadCount
processedPayloadCount
partiallyProcessedPayloadCount
failedPayloadCount
itemCount
failedItemCount
readyToComplete
```

`pendingPayloadCount`는 `RECEIVED`, `PROCESSING`, `RETRY_WAIT`의 합이다.

`processedPayloadCount`는 오류 item 없이 끝난 `PROCESSED` Job 수다.

`partiallyProcessedPayloadCount`는 failure evidence와 함께 끝난 Job 수다.

`failedPayloadCount`는 페이지 처리나 시스템 재시도가 최종 실패한 Job 수다.

`itemCount`와 `failedItemCount`는 Job 수가 아니라 원문 내부 item 수의 합이다.
readiness는 상태를 바꾸지 않는다.
조회 중 Job 집계와 target 집계가 서로 다른 시점을 보지 않도록 repeatable-read transaction의 같은 snapshot을 사용한다.

`repeatable read`는 한 transaction 안에서 이미 읽은 데이터의 기준 시점을 유지하는 DB 격리 수준이다.

## readyToComplete는 성공 여부가 아니다

`readyToComplete=true`는 필요한 비동기 신호가 도착해 완료 판정을 시도할 수 있다는 뜻이다.
모든 결과가 성공했다는 뜻은 아니다.
예를 들어 terminal Job이 모두 `FAILED`여도 더 기다릴 비동기 처리가 없다면 일부 operation의 readiness는 true일 수 있다.
반대로 Job이 모두 terminal이어도 아직 결과가 도착하지 않은 target이 있으면 false일 수 있다.
공통 원리는 다음과 같다.

- pending Job이 있으면 아직 처리 중이므로 false다.
- 최초 원문이 반드시 필요한 작업은 terminal Job이 한 건 이상 있어야 한다.
- 보강 대상이 0건인 작업은 원문 Job 없이도 완료 판단이 가능할 수 있다.
- target을 따로 추적하는 작업은 모든 target이 수신, 외부 실패 또는 의도적 제외로 설명되어야 한다.
- 일부 작업은 `FAILED` Job이 있으면 완료 요청 전에 운영 복구가 필요하다.
- 여러 단계가 있는 작업은 전용 stage 정책까지 만족해야 한다.
이 차이는 같은 상태 이름의 의미를 바꾸는 것이 아니라 operation이 완료되기 위한 추가 조건이 서로 다르기 때문이다.

## readiness 조회와 complete는 다른 보장이다

readiness는 한 시점의 읽기 전용 snapshot이다.
조회 직후 다른 transaction이 새 Job이나 target 결과를 commit할 수 있다.
따라서 호출자는 readiness 응답만 믿고 operation 상태를 직접 바꾸지 않는다.
실제 complete 요청은 쓰기 transaction에서 다음 절차를 다시 수행한다.

```mermaid
sequenceDiagram
    participant C as Collector
    participant B as Backend
    participant D as Database

    C->>B: readiness 조회
    B->>D: 같은 snapshot에서 Job과 target 집계
    D-->>B: 집계 결과
    B-->>C: readyToComplete와 실패 수
    C->>B: operation complete 요청
    B->>D: run과 operation row lock
    B->>D: Job, target, count 불변식 재조회
    alt 아직 미완료 또는 모순
        B-->>C: 완료 거부
    else 최종 판정 가능
        B->>D: 결과 reconcile과 operation 상태 commit
        B-->>C: 완료 결과
    end
```

`reconcile`은 여러 원문, target과 기존 결과를 대조해 이번 실행의 최종 게시 결과를 정하는 과정이다.
complete transaction은 pending 여부, terminal 합계, item count 등식과 target 누락을 다시 검증한다.
필요하면 현재 결과를 교체하거나 마지막 정상 결과를 보존하고 operation 상태를 함께 commit한다.
이 재검사는 readiness와 complete 사이의 경쟁 조건을 막는다.

`경쟁 조건`은 실행 순서가 우연히 달라질 때 결과가 잘못되는 문제다.

## 부분 성공은 두 범위를 구분한다

Job의 `PARTIALLY_PROCESSED`와 operation의 `PARTIALLY_FAILED`는 같은 범위의 말이 아니다.

```text
PARTIALLY_PROCESSED Job
  원문 한 묶음을 끝까지 처리했고 item failure evidence가 있음
PARTIALLY_FAILED operation
  수집 작업 전체에서 일부 결과는 게시했지만 일부 target 또는 Job은 실패함
```
한 Job이 부분 성공이어도 다른 Job과 target 결과를 합친 operation은 정책에 따라 완료될 수 있다.
반대로 모든 Job이 `PROCESSED`여도 외부 호출 실패로 끝난 target이 있으면 operation은 부분 실패일 수 있다.
운영 지표에서는 두 값을 섞지 않고 Job 범위와 operation 범위를 따로 본다.

## 전체 실패도 범위를 명시한다

`all failed`라는 표현만으로는 무엇이 전부 실패했는지 알 수 없다.

- 한 payload의 모든 일반 item 실패: 보통 그 Job은 `FAILED`다.
- 모든 purchase item 실패: 페이지를 끝까지 해석했다면 Job은 `PARTIALLY_PROCESSED`일 수 있다.
- 한 operation의 모든 Job 실패: 더 기다릴 일은 없어도 complete가 거부되거나 operation 실패로 판정될 수 있다.
- 선택한 모든 target의 외부 호출 실패: 원문 Job이 0건이어도 target 수신은 끝났으므로 최종 실패 판정이 가능하다.
- 일부 target 실패: 마지막 정상 데이터를 보존하면서 operation을 부분 실패로 끝낼 수 있다.
따라서 알림과 runbook에는 항상 payload, Job, target, operation 중 어느 범위인지 함께 적는다.

## 관측해야 할 신호

`observability`, 즉 관측 가능성은 내부 상태를 로그와 수치로 추론할 수 있는 능력이다.
최소한 다음 값을 payload type과 operation별로 본다.

- `RECEIVED`, `PROCESSING`, `RETRY_WAIT` 적체 수와 가장 오래된 대기 시간
- 평균·최대 처리 시도 횟수와 최대 시도 소진 수
- stale recovery 수
- queue 제출 거부 수
- `PARTIALLY_PROCESSED`, `FAILED` 비율
- 실패 item 수와 제외 item 수
- readiness의 missing target 수
- 원문이 없는 orphan Job 또는 Job이 없는 원문 같은 연결 모순
공통 처리 로그는 jobId, requestKey, payload type, 시도 횟수와 오류 분류를 함께 남겨야 한다.
복구 scheduler 완료 로그에는 후보, 제출 성공, 제출 실패, 소진 실패 확정 건수가 포함된다.
queue 거부는 데이터 실패와 다른 event code로 기록한다.
관리자 source trace에서는 공고에 연결된 원문 endpoint, request key, source payload ID, Job 상태, 시도 횟수와 count를 확인할 수 있다.
failure table의 raw item과 error code는 어떤 데이터가 누락됐는지 확인하는 근거다.

## 같은 회차의 실패 통지만 복구하기

통합 공고 수집 DAG `nara_bid_notice_enrichment_sync`에서는 수집 실패를 판정하는 Task와
그 실패를 Backend에 알리는 Task를 분리한다. 예를 들어 면허제한 수집이 실패한 뒤 Backend 연결도 끊겼다면,
연결이 회복됐을 때 필요한 것은 같은 면허제한 operation의 실패 통지다. 나라장터 원문을 다시 조회할 필요는 없다.

먼저 어느 단계가 실패했는지 구분한다.

| 구분 | 확인할 근거 | 복구에서 지킬 경계 |
| --- | --- | --- |
| 원문 수집 실패 | 필수 수집·ingest·readiness·complete Task의 실제 상태와 관찰 판정 | 수집 실패는 그대로 남기고 Backend 종료 통지를 별도로 확인한다. |
| Backend 실패 통지의 일시 오류 | 통지 Task의 timeout, 연결 오류, HTTP 429·5xx와 재시도 상태 | 같은 회차·operation으로 통지를 재시도하며 원문 수집을 반복하지 않는다. |
| 통지 재시도 소진 | 통지 Task의 실패 상태와 시도 횟수, `willRetry=false` 로그 | 통신 복구와 식별자 확인 후 해당 통지 Task만 재실행한다. |

통지 Task는 일시 오류에 대해 최초 실행을 포함해 최대 3회 시도하며 재시도 간격은 60초다.
응답의 회차·operation 불일치 같은 계약 오류는 재시도 가능한 통신 오류와 다르다.
관찰 상태나 회차 ID가 확인되지 않으면 실패 API를 추측해서 호출하지 않으며, 통지 성공으로 처리하지 않는다.

### 재실행 전에 같은 회차인지 확인한다

Airflow에서 `dag_id`, `run_id`, 통지 `task_id`, `map_index=-1`을 확인하고,
같은 DagRun의 `create_collection_run` XCom에서 양의 정수 `collectionRunId`를 확보한다.
이 값과 대상 `operation`을 Backend 기록 및 통지 로그와 대조한다.
Airflow `run_id`와 Backend `collectionRunId`는 서로 다른 식별자다.
날짜나 window가 같다는 이유로 같은 회차라고 판단하지 않으며, 회차 ID를 확보하지 못하면 복구를 멈춘다.
ID를 추정하거나 통지 복구용 새 Collection Run을 만들지 않는다.

대상 `observe_<operation 소문자>_operation` Task가 실제로 `success`인지 확인하고,
그 결과의 `operation`, `status`, `reason`을 읽는다. XCom이 남아 있다는 사실만으로 관찰 Task의 성공을 인정하지 않는다.
관찰 Task의 `success`는 관찰을 수행했다는 뜻이다. 수집 판정인 `SUCCESS`, `FAILED`, `UPSTREAM_FAILED`,
`UNCONFIRMED`와 구분한다. 정상 0건·skip의 기준은 [수집 실패 판정과 통지](overview.md#통합-공고-수집의-실패-판정과-통지)를 따른다.

다음 표는 이 DAG에서만 사용하는 통지 Task다. 네 Task는 모두 비분할 Task이므로 `map_index=-1`이다.

| Operation | 통지 `task_id` |
| --- | --- |
| `BID_NOTICE_LIST` | `notify_bid_notice_list_operation_failure` |
| `LICENSE_LIMIT` | `notify_license_limit_operation_failure` |
| `PARTICIPATION_REGION` | `notify_participation_region_operation_failure` |
| `PURCHASE_ITEM` | `fail_purchase_item_operation` |

### 통지 Task만 재실행한다

1. 통신 장애가 해소됐고 해당 통지 Task의 자동 재시도가 끝났는지 확인한다. 계약 오류나 식별자 미확인은 통신 복구만으로 해결됐다고 간주하지 않는다.
2. 면허제한·참가가능지역·구매품목 통지를 복구할 때는 선행 공고 목록 통지의 실제 성공과 `NOT_REQUIRED` 또는 `NOTIFIED` 결과를 먼저 확인한다. 선행 통지가 실패했다면 그 통지 Task부터 복구한다.
3. 확인한 같은 `dag_id`·`run_id`의 통지 `task_id`·`map_index=-1`만 clear해 재실행한다. clear 대상에 upstream, downstream, 다른 회차를 포함하지 않는다. 전체 DAG, 원문 수집, `create_collection_run`, 관찰 Task, 형제 수집, `assert_*_operation_result`를 함께 clear하지 않는다.
4. 재실행한 통지 Task의 실제 성공과 반환 결과를 확인한다. `NOTIFIED`라면 같은 회차·operation의 `backendOperationStatus`, `backendRunStatus`, `duplicate`를 대조한다. `NOT_REQUIRED`라면 수집 성공 또는 선행 실패로 별도 통지가 필요 없다는 판정 근거를 확인한다.
5. 수집 실패 Task와 최종 결과 확인 Task가 보존됐고, 통지 복구가 끝난 뒤 최종 DagRun에 기존 실패가 남는지 확인한다. 독립된 형제 수집, 저장된 원문과 기존 완료 결과도 함께 보존한다.

공고 목록 통지가 복구되면 자식 통지 Task는 필요한 경우 현재 수집 Task 상태를 다시 관찰한다.
따라서 이전 관찰 결과가 `UNCONFIRMED`였다는 이유만으로 관찰 Task나 원문 수집까지 다시 실행하지 않는다.
공고 목록의 실패 종료로 후속 operation도 닫혔다면 자식 통지는 별도 실패 요청이 필요 없을 수 있다.
반대로 공고 목록 완료 응답만 유실되어 Backend에 기존 `COMPLETED`·`PARTIALLY_FAILED` 결과가 남았다면,
실행하지 못한 자식은 자신의 실패를 별도로 통지할 수 있다. 재관찰 후에도 미확인이면 성공으로 간주하지 않는다.

Backend가 이미 종료한 operation은 중복 통지에 기존 terminal 결과를 반환할 수 있다.
`COMPLETED`, `PARTIALLY_FAILED`, `FAILED`, `SKIPPED`, `ABORTED` 중 반환된 기존 결과를 보존하며,
통지를 성공시키려고 완료 결과를 실패로 바꾸거나 원문을 덮어쓰지 않는다.
통지 Task의 성공은 실패 전달의 복구다. 실제 수집 실패를 성공으로 바꾸는 절차가 아니다.

## 운영자 복구 순서

아래 순서는 Backend 원문 처리 Job의 복구에 적용한다. Airflow 실패 통지만 복구할 때는 위 절차를 사용한다.

1. readiness에서 pending, failed Job과 missing target 중 무엇이 완료를 막는지 확인한다.
2. jobId와 requestKey로 처리 로그, source trace, 원문과 failure evidence를 연결한다.
3. `RECEIVED`면 queue 포화나 scheduler 동작 여부를 확인한다.
4. `RETRY_WAIT`면 `next_retry_at`과 의존 DB·network 장애가 해소됐는지 확인한다.
5. stale `PROCESSING`이면 timeout과 처리 시간 분포를 비교하고 scheduler 재선점과 token 교체를 확인한다.
6. `FAILED`면 영구 데이터 실패인지 최대 시스템 재시도 소진인지 오류 code와 evidence로 구분한다.
7. 원인을 고친 뒤 도메인에 마련된 repair, 재개 또는 재수집 경로로 새 실행을 만든다.
8. complete를 다시 호출하기 전에 새 readiness snapshot과 count 불변식을 확인한다.
공통 scheduler가 자동으로 다루는 범위는 `RECEIVED`, 기한이 지난 `RETRY_WAIT`, stale `PROCESSING`이다.
terminal `FAILED` Job을 운영자가 임의로 `RECEIVED`로 UPDATE하는 것은 표준 복구 절차가 아니다.
그렇게 하면 request key 멱등성, 처리 시도 횟수, target 결과와 failure evidence의 관계를 깨뜨릴 수 있다.
영구 원문 문제를 수정해야 한다면 기존 증거를 덮어쓰지 않고 도메인별 공식 repair 경로와 새로운 논리 요청 identity를 사용한다.
현재 공통 runtime은 모든 payload type을 다시 여는 하나의 범용 관리자 endpoint를 제공하지 않는다.
따라서 공식 복구 경로가 없는 종류는 코드를 추가하거나 승인된 운영 절차를 마련하기 전까지 수동 상태 변경으로 우회하지 않는다.

## 운영 판단 체크리스트

- 접수 성공을 처리 완료로 오해하지 않았는가?
- queue 거부를 데이터 실패로 분류하지 않았는가?
- `next_retry_at` 이전의 대기를 stuck으로 오해하지 않았는가?
- stale 기준보다 짧은 정상 처리 시간을 강제 복구하지 않았는가?
- readiness true를 성공으로 오해하지 않았는가?
- Job 부분 성공과 operation 부분 실패를 구분했는가?
- all failed의 범위를 payload, target, operation 중 하나로 명시했는가?
- complete transaction의 재검사를 우회하지 않았는가?
- terminal Job을 직접 수정하지 않고 공식 repair 경로를 사용했는가?
- 통지 복구에서 같은 회차·operation의 통지 Task만 재실행하고 수집 실패와 최종 판정을 보존했는가?

## 관련 문서

- [Source payload 처리](source-payload-processing.md)
- [나라장터 수집 Runtime 개요](overview.md)
- [부분 성공을 보존하는 결정](../../decisions/ADR-0003-source-payload-partial-success.md)
- [Backend가 원문 처리 비동기를 소유하는 결정](../../decisions/ADR-0006-backend-owned-async-source-payload-processing.md)

통지 재시도·선행 통지 복구 후 재관찰은 [통지와 최종 결과 확인 코드](https://github.com/mate-pjt/mate-pipelines/blob/08d8a118880ec892c1d7889804087f6f14841fcf/components/mate_pipelines/bid_notice_enrichment/collection_run_flow.py),
통지 Task만 clear했을 때 다른 Task 상태와 회차 XCom을 보존하는 기준은 [실패 통지 복구 회귀 테스트](https://github.com/mate-pjt/mate-pipelines/blob/08d8a118880ec892c1d7889804087f6f14841fcf/tests/test_mat203_finalization_integration.py)에서 확인한다.

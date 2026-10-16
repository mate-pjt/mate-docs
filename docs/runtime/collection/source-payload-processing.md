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
최초 접수에서는 API 응답 한 묶음과 Job 하나를 함께 만든다. 하나의 Job이 여러 응답을 합쳐 처리하지 않는다.

원문 하나가 평생 Job 하나만 가진다는 뜻은 아니다. 업종 마스터는 종료된 실패를 명시적으로 재처리할 때 같은 원문에 새 Job을 연결한다. 현재 처리 Job과 과거 처리 Job을 구분하므로, 원문은 한 번 보관하면서 시도별 결과와 실패 근거를 남길 수 있다. 다른 원문 종류에 이 복구 방식을 자동으로 적용하지는 않는다.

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
직접 연결하는 source payload의 `processing_job_id`에는 unique 규칙도 둔다. 업종 마스터의 이 값은 현재 처리 Job을 가리키며, 별도의 연결 이력이 각 Job과 원문 하나의 소속을 보존한다.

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
업종 마스터도 기본 정보와 관계의 결과를 구분한다. 관계 오류 때문에 성공 item이 0이어도 유효한 기본 업종이 실제 저장됐다면 `PARTIALLY_PROCESSED`가 될 수 있다. 따라서 item 성공 건수와 기본 업종 저장 건수는 같은 지표가 아니다. 관계가 보류된 항목의 위치와 이유, 기본 정보 저장 성과를 각각 남긴다.
깨진 envelope처럼 item 분류 자체를 신뢰할 수 없는 경우에는 이 예외를 적용하지 않고 `FAILED`다.

## 업종 마스터의 재시도와 명시 재처리

일시적인 DB 오류에서 다시 실행하는 것과, 종료된 실패를 새 해석으로 복구하는 것은 서로 다르다.

| 구분 | 작업과 원문 | 지키는 경계 |
|---|---|---|
| 기술 재시도 | 같은 Job과 같은 원문을 다시 처리한다. | 공통 claim, 시도 횟수, 대기 시각과 processing token으로 실행을 통제한다. |
| 명시 재처리 | 같은 원문에 이전 Job을 가리키는 새 Job을 연결한다. | 이전 종료 상태와 실패 이력을 보존하고 현재 처리 Job만 교체한다. |

명시 재처리는 요청자가 알고 있는 현재 Job이 실제 현재 Job과 같고, 그 Job이 `FAILED` 또는 `PARTIALLY_PROCESSED`이며 아직 관계 반영에 사용되지 않은 원문에 한해 허용한다. 전체 반영뿐 아니라 부분 반영에 사용된 원문도 새 시도로 바꿔 과거 반영 근거를 움직이지 않는다. 과거 구조에서 이관한 원문은 미반영임을 확인할 근거도 필요하다.

같은 복구 식별자로 요청을 반복하면 처음 만든 후속 Job을 반환한다. 서로 다른 요청이 동시에 현재 Job을 갈라놓거나, 오래된 Job을 기준으로 새 복구를 덧붙이지 못하게 검증한다. 새 Job을 만들더라도 원문의 수집 시각이 최신으로 바뀌지는 않으므로 오래된 관측값으로 최신 업종을 덮어쓰지 않는다.

## 업종 전체 수집은 페이지 처리와 관계 반영을 구분한다

업종 코드·이름 같은 기본 정보는 정상 항목부터 저장할 수 있다. 그러나 한 페이지에 어떤 관계가 없다는 사실만으로 그 관계가 폐지됐다고 판단할 수는 없다. 관계를 반영하기 전에는 전체 범위인 `FULL` 회차의 페이지와 기본 정보가 완전한지 먼저 검산한다. 이 검산을 통과하면 정상 관계는 반영하고 문제 관계만 보류할 수 있다.

| 단위 | 끝났다는 뜻 | 아직 뜻하지 않는 것 |
|---|---|---|
| 원문 접수 | 원문과 처리 Job을 안전하게 보관했다. | 기본 정보 처리 완료 |
| 페이지 정상·부분 처리 종료 | 기본 정보 처리와 실패 분류가 끝났다. | 현재 관계 집합 교체 |
| 전체 회차의 전체·부분 반영 | 채택한 정상 관계와 보류 근거를 구분하고 관계 변경을 확정했다. | 원천 API가 수집 내내 같은 시점의 데이터를 제공했다는 보장 |

정상 경로는 다음과 같다.

1. Pipelines가 전체 수집 회차를 등록하고 각 페이지를 그 회차에 연결해 전달한다.
2. Backend는 원문별 Job으로 기본 정보와 실패 위치를 저장한다. 이 단계에서는 현재 관계를 교체하지 않는다.
3. Pipelines가 모든 페이지의 전송을 마친 뒤 회차 상태를 조회해 건수·누락·실패를 대조하고, 처리 중인 Job이 없을 때까지 기다린다. 그때 확인한 회차 revision을 고정해 완료를 요청한다. 완료 요청에 원문이나 Job 목록을 다시 보내는 것이 아니라 Backend에 보존된 회차 자료를 검증한다.
4. Backend는 전체 범위, 페이지와 건수의 일치, 기본 코드의 중복·누락과 각 원문의 현재 Job을 확인한다. 전체 기본 정보가 검산된 경우에만 같은 회차의 기본 항목으로 관계의 빈 이름을 보완한다. 다른 회차의 이름이나 임의 추정으로 근거를 만들지 않는다. 이후 관계별 정상·보류 여부와 현재 관계의 변경을 계산한다.
5. 반영 직전에도 처리 결과와 관계 기준이 바뀌지 않았는지 다시 검사한다. 통과하면 허용된 관계 변경, 최종 검산의 실패 기록, 반영에 사용한 Job과 완료 상태를 같은 transaction으로 확정한다.

### 전체 반영·부분 반영·차단의 차이

회차 상태와 관계 반영 상태는 다음 조합으로 읽는다. 페이지 Job의 `PARTIALLY_PROCESSED`와 회차의 부분 반영은 서로 다른 단계의 결과다.

| 결과 | `runStatus` / `relationPublicationStatus` | 의미 |
|---|---|---|
| 전체 반영 | `APPLIED` / `COMMITTED` | 전체 범위 검산을 통과했고 보류 관계가 없다. 정상 관계의 추가·이름 변경과 부재에 따른 비활성화를 반영한다. |
| 부분 반영 | `PARTIALLY_APPLIED` / `PARTIALLY_COMMITTED` | 전체 기본 정보 검산을 통과했고 정상 관계가 1쌍 이상 있으나 일부 관계는 보류됐다. 정상 관계의 추가·이름 변경만 반영한다. |
| 차단 | `BLOCKED` / `BLOCKED` | 기본 정보·페이지 구조 오류, 현재 관계의 중복 모순, 정상 관계 없이 보류만 남은 경우 등으로 관계를 반영하지 않는다. 앞서 저장한 유효 기본 정보는 남을 수 있다. |
| 미완료 | `INCOMPLETE` / `WAITING_FOR_RUN` | 페이지가 덜 도착했거나 Job이 처리 중인 경우처럼 아직 완료 판단에 필요한 근거가 모이지 않았다. |

부분 반영에서는 어떤 기존 관계가 이번 응답에 없더라도 그 부재를 비활성화 근거로 쓰지 않는다. 보류된 관계 때문에 전체 관계 집합을 확정할 수 없기 때문이다. 다만 정상 관계의 허용 업종 이름이 바뀌면 이전 행을 닫고 새 행을 남긴다. 이 이름 변경은 `updatedRelationCount`에 세며, 부재에 따른 `deactivatedRelationCount`에는 중복으로 세지 않는다.

관계를 채택했는지와 DB를 변경했는지도 다르다. 정상 관계가 이미 같은 값으로 저장돼 추가·변경이 0건이어도, 정상 관계가 1쌍 이상이고 일부 관계가 보류됐다면 부분 반영이다. 반대로 같은 제한·허용 코드 쌍에 오류가 있으면 다른 위치의 정상 중복으로 그 오류를 우회하지 않는다. 같은 쌍의 이름 충돌도 해당 쌍의 모든 관측을 보류한다.

전체 업종이 0건이라는 응답과, 정상 업종을 모두 받은 결과에서 허용 관계가 비어 있다는 관측은 다르다. 전자는 기존 전체 관계를 지우는 근거로 쓰지 않는다. 후자는 업종이 1건 이상인 전체 회차의 완전성·최신성 및 해당 관계의 비활성화 조건까지 충족해야 반영할 수 있다. 부분 페이지나 단일 항목의 빈 값만으로 관계를 삭제하지 않는다.

### 집계 단위와 보류 근거

Backend의 회차 집계는 페이지, 원문 항목, 관계 쌍과 이름 토큰을 따로 센다. 한 항목에 관계가 여러 개 있을 수 있으므로 서로 다른 단위의 수를 더하거나 비교해 성공 여부를 판단하지 않는다.

| 집계 | 세는 단위와 의미 |
|---|---|
| `sourcePayloadCount`와 처리 상태별 payload 수 | 페이지 원문과 그 원문의 현재 Job 상태별 수 |
| `finalUnresolvedItemCount` | 기본 정보·구조 검산에서 해소하지 못한 서로 다른 항목 위치 수. 전체 0건 같은 구조 문제는 항목 수가 0이어도 차단할 수 있다. |
| `finalDeferredRelationItemCount` | 관계 오류가 남은 서로 다른 `sourcePayloadId`·`itemIndex` 조합 수. 한 항목의 여러 관계·필드 오류도 한 번만 센다. |
| `acceptedRelationPairCount` | 채택한 고유한 제한 코드 → 허용 코드 쌍 수. 기존 값과 같아 변경이 필요 없는 쌍도 포함한다. |
| `addedRelationCount`, `updatedRelationCount`, `deactivatedRelationCount` | 각각 추가, 허용 업종 이름 변경, 관측 부재로 비활성화한 고유 관계 쌍 수 |
| `resolvedNameCount` | 중복 제거 전에 실제로 채운 빈 이름 토큰 수. 다른 오류로 보류된 관계에서 채운 이름도 포함한다. |

예를 들어 한 원문 항목에 정상 관계 1개와 오류 관계 2개가 있다면, 다른 검산 조건을 충족했을 때 채택 관계는 1쌍이고 보류 항목은 1건이다. 오류 관계가 2개라는 이유로 보류 항목을 2건으로 세지 않는다. 미검산의 `null`은 확인된 0건이 아니다. 차단된 회차의 추가·변경·비활성화 집계도 `null`로 남는다.

보류 사유를 남길 때 최초 원문이나 worker 실패 이력을 덮어쓰지 않는다. 최종 검산 실패도 기존 `industry_source_payload_item_failures`에 원문·Job, 항목·관계 위치, 오류 사유와 `validationRevision`을 구분해 추가한다. `validationRevision`이 없는 worker 실패와 특정 revision의 최종 검산 실패는 별도로 읽는다. 따라서 같은 회차의 이름 보완으로 관계가 채택되더라도 과거 worker 실패 근거는 남을 수 있다.

### Airflow 완료와 다음 새 수집의 복구 범위

Pipelines는 모든 페이지의 HTTP 접수나 Job 종료만으로 관계 반영을 성공 처리하지 않는다. 완료 응답의 상태 조합과 집계를 검산한 뒤, 전체 반영은 `completionOutcome=FULL`, 부분 반영은 `completionOutcome=PARTIAL`로 끝낸다. 부분 반영도 Airflow에서는 성공이며, 완료 결과에 보류 건수를 남기고 WARNING 로그로 부분 결과를 알린다. Airflow 성공만 보고 모든 관계가 반영됐다고 판단하지 않는다.

실제 차단, 통신 재시도 소진과 계약 오류는 실패다. Pipelines는 처리 중인 Job이 있는 경우에만 기다리며, 더 처리할 Job이 없는데도 완료되지 않은 응답을 성공으로 간주하지 않는다. revision 충돌을 새 값으로 자동 덮어쓰거나 명시 재처리를 자동 실행하지 않는다.

완료 응답이 유실돼 같은 요청을 다시 보내더라도 이미 전체·부분 반영된 결과를 재사용한다. 부분 반영한 과거 회차의 상태, 실패 이력과 반영에 사용한 Job을 다시 쓰지 않는다. 보류 관계의 이름 등 누락 정보가 다음 새 `FULL` 수집에서 확인되면, 그 새 회차의 전체 검산과 관계별 판정을 거쳐 반영한다. 다음 회차에서도 근거가 부족하면 보류 또는 차단될 수 있다.

새 회차를 반영할 때도 과거 공고가 참조하는 관계 행과 당시의 근거는 물리 삭제하지 않는다. 관계 방향과 공고 근거의 업무 의미는 [업종과 면허 제한](../../domain/bid/industry-and-license.md)이 소유한다.

이 검증은 Backend가 받은 데이터의 정합성을 확인하는 장치다. 원천 API의 페이지들이 모두 동일 시점의 원자적 snapshot이라는 보장까지 만들지는 못한다.

## 여러 층의 멱등성이 함께 작동한다

한 가지 unique key만으로 전체 중복을 막는 것이 아니다.

- 접수: `request_key` unique와 insert-if-absent가 Job 중복을 막는다.
- 원문 연결: 직접 연결의 `processing_job_id` unique 또는 업종의 Job 연결 이력이 Job당 원문 하나를 보장한다.
- 실행: 조건부 claim이 동시에 실행하는 worker를 하나로 제한한다.
- 완료: processing token fencing이 오래된 worker의 쓰기를 막는다.
- 결과: 도메인 key 기반 upsert가 같은 결과 행의 중복을 막는다.
- failure: source payload와 item index 같은 고유 조합이 같은 오류의 중복을 막는다. 업종은 Job, 항목·관계 위치와 최종 검산 revision도 구분해 새 재처리나 검산이 이전 실패 근거를 덮어쓰지 않는다.
이 조합 덕분에 event 중복, scheduler 재제출, 서버 재시작이 있어도 안전하게 같은 Job을 다시 시도할 수 있다.

## 반드시 유지할 불변식

`불변식`은 어느 실행 순서에서도 항상 참이어야 하는 규칙이다.

- 최초 접수의 Job과 source payload는 함께 commit된다. 업종의 명시 재처리는 새 Job·기존 원문 연결·현재 Job 교체를 함께 commit한다.
- 같은 request key는 같은 논리 요청만 가리킨다.
- Job 하나는 원문 하나만 처리한다. 업종 원문은 현재 Job 하나와 과거 Job 이력을 구분한다.
- `PROCESSING`만 token과 처리 시작 시각을 가진다.
- `RETRY_WAIT`만 다음 재시도 시각을 가진다.
- 현재 token을 가진 worker만 결과를 확정한다.
- 정상·부분 성공의 item 수는 성공, 실패, 제외 합계와 같다.
- 결과와 최종 Job 상태는 같은 transaction에서 확정된다.
- 업종의 페이지 처리 완료는 현재 관계 반영 완료가 아니다. 전체 범위 검산 뒤 정상 관계를 반영하며, 일부 관계가 보류되면 응답 부재로 기존 관계를 비활성화하지 않는다.
이 규칙을 변경할 때는 동시 접수, 동시 claim, stale token, 결과 rollback, queue 거부를 함께 검증해야 한다.

## 관련 문서

- [복구와 readiness](recovery-and-readiness.md)
- [Backend가 원문 처리 비동기를 소유하는 결정](../../decisions/ADR-0006-backend-owned-async-source-payload-processing.md)
- [부분 성공을 보존하는 결정](../../decisions/ADR-0003-source-payload-partial-success.md)

## 규칙을 확인할 코드

- [업종 명시 재처리](https://github.com/mate-pjt/mate-backend/blob/945fb66304965f5a1390f3b180f4b0193ce04ac0/mate-api/src/main/java/kr/co/mate/mate_api/application/service/industry/sourcepayload/IndustrySourcePayloadReprocessingService.kt): 현재 Job·미반영 여부와 복구 식별자를 검사하고 이전 시도에 새 Job을 연결한다.
- [전체 회차 검산과 집계](https://github.com/mate-pjt/mate-backend/blob/945fb66304965f5a1390f3b180f4b0193ce04ac0/mate-api/src/main/java/kr/co/mate/mate_api/application/service/industry/sync/IndustryMasterSyncPreparationService.kt): 기본 정보 검산 뒤 같은 회차의 이름을 보완하고 정상 관계와 최종 오류 위치를 준비한다.
- [관계 반영 정책](https://github.com/mate-pjt/mate-backend/blob/945fb66304965f5a1390f3b180f4b0193ce04ac0/mate-api/src/main/java/kr/co/mate/mate_api/domain/industry/IndustryInclusionRelationSetPolicy.kt): 문제 관계를 보류하고 정상 관계의 변경 및 부재에 따른 비활성화 여부를 판단한다.
- [전체·부분 회차 반영](https://github.com/mate-pjt/mate-backend/blob/945fb66304965f5a1390f3b180f4b0193ce04ac0/mate-api/src/main/java/kr/co/mate/mate_api/application/service/industry/sync/IndustryMasterSyncCompletionFinalizer.kt): 반영 직전 기준을 다시 검사하고 관계 변경, 최종 실패 기록과 반영 상태를 함께 확정한다.
- [수집 측 완료 판단](https://github.com/mate-pjt/mate-pipelines/blob/08d8a118880ec892c1d7889804087f6f14841fcf/components/mate_pipelines/industry_master/sync_runtime.py): 고정 revision으로 완료를 요청하고 전체·부분 결과와 보류 건수를 구분해 남긴다.

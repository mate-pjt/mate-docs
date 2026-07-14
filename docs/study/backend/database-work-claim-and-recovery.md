# 여러 서버가 같은 작업을 처리하지 않게 만드는 DB 선점과 복구

## 1. 왜 이 문제를 공부했나

Mate는 Airflow가 나라장터 API에서 받은 원본 JSON을 backend에 전달하고, backend가 그 원본을 비동기로 정규화한다.

```text
Airflow
  -> 나라장터 API 호출
  -> 원본 JSON을 backend에 전달

Backend
  -> 원본 JSON을 DB에 먼저 저장
  -> HTTP 응답
  -> 별도 worker에서 파싱과 정규화
```

원본을 먼저 저장하는 이유는 명확하다. 정규화 코드가 실패해도 외부 API를 다시 호출하지 않고 저장된 원본으로 재처리할 수 있기 때문이다.

하지만 backend 서버가 두 대 이상이면 새로운 질문이 생긴다.

```text
backend A와 backend B가 같은 원본 처리 신호를 받으면 어떻게 될까?
서버가 처리 도중 종료되면 누가 이어서 처리할까?
죽은 줄 알고 다른 서버가 재처리했는데, 이전 서버가 뒤늦게 완료되면 어떻게 할까?
스케줄러 하나만 실행되면 중복 처리가 모두 해결되는 걸까?
```

이 글은 이 문제를 PostgreSQL을 작업 조정 장치로 사용해 해결하는 과정을 설명한다.

## 2. 결론부터 보기

Mate의 일반 공고 원본 처리는 다음 조합을 사용한다.

```text
1. 원자적인 조건부 UPDATE로 작업권 선점
2. processing_token으로 작업 소유권 확인
3. PROCESSING의 처리 시작 시각으로 오래 멈춘 작업 판별
4. recovery scheduler로 유실된 처리 신호 복구
5. ShedLock으로 여러 서버의 recovery scan 중복 축소
6. unique constraint와 upsert로 결과 저장의 멱등성 보강
```

각 장치는 해결하는 문제가 다르다.

| 장치 | 해결하는 문제 |
|---|---|
| 조건부 `UPDATE` | 같은 작업을 두 worker가 동시에 선점하는 문제 |
| `processing_token` | 이전 worker가 최신 worker의 결과를 덮어쓰는 문제 |
| `processing_started_at` | 서버 종료 등으로 멈춘 작업을 판별하는 문제 |
| recovery scheduler | 이벤트 유실이나 서버 재시작 후 작업이 방치되는 문제 |
| ShedLock | 여러 서버가 같은 recovery scan을 동시에 실행하는 문제 |
| unique constraint/upsert | 재처리 중 결과 row가 중복 저장되는 문제 |

중요한 점은 **ShedLock 하나로 모든 동시성 문제가 해결되는 것이 아니라는 것**이다.

## 3. 전체 구조

```mermaid
flowchart TD
    A["원본 JSON 저장"] --> B["상태 RECEIVED"]
    B --> C["비동기 처리 신호 발행"]
    C --> D["worker가 조건부 UPDATE로 claim"]
    D -->|"UPDATE 1건"| E["PROCESSING + processing token"]
    D -->|"UPDATE 0건"| F["다른 worker가 소유: 처리 생략"]
    E --> G["파싱과 정규화"]
    G -->|"성공"| H["PROCESSED"]
    G -->|"일부 데이터 오류"| I["PARTIALLY_PROCESSED"]
    G -->|"재시도 가능한 장애"| J["RETRY_WAIT"]
    G -->|"최종 실패"| K["FAILED"]

    L["Recovery Scheduler"] --> M["RECEIVED / 재시도 시각 도달 / 오래된 PROCESSING 조회"]
    M --> C
```

처리 상태의 의미는 다음과 같다.

| 상태 | 의미 |
|---|---|
| `RECEIVED` | 원본 저장은 끝났지만 아직 처리권을 가져간 worker가 없음 |
| `PROCESSING` | 특정 worker가 처리권을 가지고 정규화 중 |
| `RETRY_WAIT` | 일시 장애로 재시도 시각까지 대기 중 |
| `PROCESSED` | 모든 처리 대상이 정상 반영됨 |
| `PARTIALLY_PROCESSED` | 정상 item은 반영했고 일부 item 실패를 기록함 |
| `FAILED` | 재시도 한도를 넘었거나 전체 처리가 불가능함 |

## 4. 가장 먼저 떠올리기 쉬운 잘못된 구현

### 4.1 조회한 뒤 수정하기

처음에는 다음 코드가 자연스럽게 보인다.

```kotlin
val payload = repository.findById(id) ?: return

if (payload.status != RECEIVED) {
    return
}

repository.updateStatus(id, PROCESSING)
process(payload)
```

서버가 하나이고 요청이 항상 하나씩만 들어오면 잘 동작한다. 하지만 두 worker가 동시에 실행되면 문제가 생긴다.

```text
초기 상태: RECEIVED

worker A: SELECT -> RECEIVED 확인
worker B: SELECT -> RECEIVED 확인

worker A: UPDATE -> PROCESSING
worker B: UPDATE -> PROCESSING

worker A: 처리 시작
worker B: 같은 작업 처리 시작
```

`SELECT`와 `UPDATE`가 서로 다른 DB 명령이기 때문에, 두 worker가 모두 오래된 `RECEIVED` 상태를 읽을 수 있다. 이를 check-then-act race condition이라고 볼 수 있다.

애플리케이션에서 먼저 확인하고 나중에 행동하는 사이에 다른 실행 주체가 상태를 바꿀 수 있는 것이다.

### 4.2 JVM의 synchronized 사용하기

다음처럼 JVM lock을 걸 수도 있다.

```kotlin
@Synchronized
fun process(id: Long) {
    // ...
}
```

하지만 `synchronized`는 같은 JVM 안의 thread만 조정한다.

```text
backend A JVM의 lock
backend B JVM의 lock
```

두 서버는 서로 다른 메모리를 사용하므로 각각 lock을 획득한다. 다중 인스턴스 환경에서는 해결책이 아니다.

### 4.3 recovery scheduler에 ShedLock만 사용하기

ShedLock으로 scheduler를 한 서버에서만 실행하면 scan 중복은 줄어든다. 하지만 다음 처리 경로는 여전히 동시에 존재할 수 있다.

```text
원본 저장 직후 발행된 event
recovery scheduler가 다시 제출한 작업
운영자의 수동 재처리 요청
Airflow의 중복 HTTP 요청
```

따라서 scheduler가 하나라는 사실만으로 payload worker도 하나라고 보장할 수 없다. 최종 중복 방지는 payload row 자체에서 해야 한다.

## 5. 핵심 해결책: 조건부 UPDATE 한 번으로 선점하기

처리 가능 여부 확인과 상태 변경을 하나의 SQL로 합친다.

```sql
UPDATE bid_notice_source_payloads
SET status = 'PROCESSING',
    processing_token = :processing_token,
    processing_started_at = :claimed_at,
    processing_attempt_count = processing_attempt_count + 1,
    next_retry_at = NULL,
    updated_at = :claimed_at
WHERE id = :source_payload_id
  AND deleted_at IS NULL
  AND status = 'RECEIVED'
RETURNING *;
```

판단 기준은 단순하다.

```text
UPDATE 결과 1건
-> 내가 처리권을 획득함

UPDATE 결과 0건
-> 이미 다른 worker가 처리 중이거나 완료함
-> 이번 실행은 생략
```

여기서 중요한 것은 `UPDATE`가 단순 상태 변경이 아니라 **처리권 획득 연산**이라는 점이다. 보통 이런 연산을 claim이라고 부른다.

## 6. 두 서버가 동시에 UPDATE하면 PostgreSQL 내부에서 무슨 일이 일어날까

초기 row를 다음과 같이 가정한다.

```text
id = 100
status = RECEIVED
processing_token = NULL
```

backend A와 backend B가 거의 동시에 조건부 UPDATE를 실행한다.

```mermaid
sequenceDiagram
    participant A as Backend A
    participant P as PostgreSQL
    participant B as Backend B

    A->>P: UPDATE id=100 WHERE status=RECEIVED
    P-->>A: row lock 획득

    B->>P: UPDATE id=100 WHERE status=RECEIVED
    Note over B,P: 같은 row가 잠겨 있어 대기

    A->>P: status=PROCESSING, token=AAA
    A->>P: COMMIT
    P-->>A: UPDATE 1건 반환

    Note over P,B: B가 최신 row와 WHERE 조건을 다시 확인
    P-->>B: status가 PROCESSING이므로 UPDATE 0건
```

시간 순서로 풀면 다음과 같다.

1. A가 대상 row를 먼저 수정하려고 한다.
2. PostgreSQL은 A에게 해당 row의 수정 lock을 준다.
3. B도 같은 row를 수정하려 하지만 A의 transaction이 끝나기를 기다린다.
4. A가 상태를 `PROCESSING`으로 바꾸고 commit한다.
5. B가 대기에서 깨어난다.
6. PostgreSQL은 B의 `WHERE status = 'RECEIVED'` 조건을 최신 row 기준으로 다시 판단한다.
7. 현재 상태는 `PROCESSING`이므로 B가 수정할 row는 0건이다.

결과적으로 A만 작업을 처리한다.

```text
backend A -> UPDATE 1건 -> claim 성공
backend B -> UPDATE 0건 -> claim 실패, 처리 생략
```

### 6.1 MVCC와 row lock의 역할

PostgreSQL은 MVCC(Multi-Version Concurrency Control)를 사용한다. 일반 조회는 transaction마다 볼 수 있는 row version을 기준으로 동작하고, 쓰기는 같은 row를 동시에 변경하지 못하도록 조정한다.

이 문제에서 중요한 성질은 두 가지다.

```text
일반 SELECT
-> 다른 transaction이 commit하기 전의 version을 볼 수 있음

같은 row를 변경하는 UPDATE
-> 다른 UPDATE와 충돌하면 대기
-> 앞선 UPDATE가 끝난 뒤 조건을 다시 판단
```

그래서 단순 `SELECT -> UPDATE`는 경쟁 조건이 있지만, 상태 조건을 포함한 단일 `UPDATE`는 선점 연산으로 사용할 수 있다.

### 6.2 애플리케이션 lock보다 DB 조건이 중요한 이유

모든 backend 인스턴스는 같은 PostgreSQL을 바라본다.

```text
backend A ─┐
backend B ─┼─> PostgreSQL의 동일 payload row
backend C ─┘
```

처리권의 기준을 각 JVM 메모리가 아니라 공유 DB row에 두면, 서버 수가 늘어도 같은 규칙으로 경쟁할 수 있다.

## 7. processing token은 왜 필요한가

상태를 `PROCESSING`으로 바꾸는 것만으로는 한 가지 문제가 남는다.

### 7.1 늦게 끝난 worker 문제

다음 상황을 생각해보자.

```text
10:00 worker A가 payload 100 선점
      token = AAA

10:05 A의 처리가 매우 오래 걸려 timeout 기준을 넘김

10:06 recovery가 payload 100을 멈춘 작업으로 판단
      worker B가 재선점
      token = BBB

10:07 B가 처리 완료

10:08 A가 뒤늦게 처리 완료
```

완료할 때 `id`만 확인하면 A가 B의 최신 결과를 덮어쓸 수 있다.

```sql
UPDATE bid_notice_source_payloads
SET status = 'PROCESSED'
WHERE id = 100;
```

이를 막기 위해 완료 쿼리에도 소유권 token을 요구한다.

```sql
UPDATE bid_notice_source_payloads
SET status = 'PROCESSED',
    processing_token = NULL,
    processing_started_at = NULL,
    processed_at = NOW()
WHERE id = 100
  AND status = 'PROCESSING'
  AND processing_token = 'AAA';
```

현재 DB token이 `BBB`라면 A의 UPDATE 결과는 0건이다. A는 더 이상 처리권자가 아니므로 자신의 결과를 반영하지 못한다.

이 token은 오래된 실행 주체를 차단하는 **fencing token 역할**을 한다.

### 7.2 UUID token과 증가하는 fencing token의 차이

엄밀한 분산 시스템에서 fencing token은 보통 단조 증가하는 숫자를 사용한다. 외부 저장소도 더 큰 token만 받아들이게 만들 수 있기 때문이다.

Mate에서는 결과를 같은 PostgreSQL에 저장하고 `processing_token = :token` 조건으로 현재 소유권을 검사한다. 이 범위에서는 임의 UUID도 소유권 식별자로 충분하다.

하지만 DB 밖의 외부 시스템에 부작용을 발생시킨다면 UUID 일치 확인만으로 부족할 수 있다.

```text
이메일 발송
외부 결제 승인
외부 파일 업로드
다른 서비스 API 호출
```

외부 시스템까지 오래된 worker를 거부해야 한다면 단조 증가 token, idempotency key 또는 outbox 같은 별도 설계가 필요하다.

## 8. 서버가 처리 도중 종료되면 어떻게 복구할까

DB claim만 사용하면 worker가 죽었을 때 row가 계속 `PROCESSING`에 머물 수 있다.

```text
RECEIVED
-> worker A가 PROCESSING으로 선점
-> 서버 강제 종료
-> 완료 상태를 저장할 실행 주체가 없음
```

그래서 `processing_started_at`을 함께 저장한다.

```text
status = PROCESSING
processing_token = AAA
processing_started_at = 10:00
```

recovery scheduler는 현재 시각과 비교해 너무 오래된 작업을 찾는다.

```sql
SELECT id
FROM bid_notice_source_payloads
WHERE status = 'RECEIVED'
   OR (status = 'RETRY_WAIT' AND next_retry_at <= NOW())
   OR (
        status = 'PROCESSING'
        AND processing_started_at <= :stale_started_before
   )
ORDER BY created_at, id
LIMIT :batch_size;
```

후보가 되는 경우는 세 가지다.

1. 원본은 저장됐지만 비동기 event가 유실되어 `RECEIVED`에 남은 경우
2. 일시 장애 후 재시도 시각이 된 `RETRY_WAIT`
3. 서버 종료나 hang으로 처리 제한 시간을 넘긴 `PROCESSING`

recovery는 후보 ID를 다시 dispatcher에 제출한다. 실제 처리 직전에는 모든 실행이 다시 claim을 통과한다.

```text
후보 조회
-> 처리 가능해 보이는 ID를 찾음

claim
-> 지금 이 순간에도 실제로 처리 가능한지 원자적으로 확정
```

후보 조회 결과 자체를 작업권으로 사용하지 않는 것이 중요하다. 조회 직후 다른 worker가 먼저 처리할 수 있기 때문이다.

## 9. 오래된 PROCESSING을 어떻게 재선점할까

claim 조건은 `RECEIVED`만 보지 않는다.

```sql
WHERE id = :source_payload_id
  AND (
       status = 'RECEIVED'
       OR (
            status = 'RETRY_WAIT'
            AND next_retry_at <= :claimed_at
       )
       OR (
            status = 'PROCESSING'
            AND processing_started_at <= :stale_started_before
       )
  )
```

stale한 `PROCESSING`을 재선점하면 새로운 token으로 교체한다.

```text
이전 token AAA
-> 새로운 claim
-> token BBB
```

이후 이전 worker A가 완료하려 해도 token이 달라 거부된다.

### 9.1 processing timeout 설정의 위험

timeout이 너무 짧으면 정상적으로 오래 걸리는 작업을 죽은 것으로 오판한다.

```text
정상 최대 처리 시간: 3분
processing timeout: 1분

-> 아직 실행 중인 작업을 recovery가 재선점
```

token 덕분에 오래된 worker의 최종 상태 변경은 막을 수 있지만, 두 worker가 parsing과 계산을 동시에 수행해 자원을 낭비할 수 있다. 중간 결과 저장이 완전히 멱등하지 않다면 더 위험하다.

따라서 timeout은 다음을 보고 정해야 한다.

- payload 크기와 페이지당 item 수
- 평소 처리 시간의 p95/p99
- DB 부하가 높을 때의 처리 시간
- 외부 I/O 포함 여부
- 장애 탐지에 허용할 수 있는 지연

## 10. RETRY_WAIT는 왜 바로 다시 실행하지 않을까

DB 일시 장애처럼 다시 시도하면 성공할 가능성이 있는 오류가 발생할 수 있다.

즉시 무한 재시도하면 장애 중인 DB에 더 큰 부하를 준다.

```text
실패
-> 즉시 재시도
-> 다시 실패
-> 즉시 재시도
-> 장애 시스템에 요청 폭주
```

그래서 다음 재시도 시각을 저장한다.

```text
status = RETRY_WAIT
next_retry_at = 10:05
processing_token = NULL
```

recovery는 `next_retry_at <= now`가 된 작업만 다시 제출한다. 재시도 간격은 고정값이나 exponential backoff로 계산할 수 있다.

```text
1차 실패 -> 1분 후
2차 실패 -> 5분 후
3차 실패 -> 15분 후
최대 횟수 초과 -> FAILED
```

## 11. ShedLock은 정확히 무엇을 막는가

backend가 세 대라면 각 서버의 `@Scheduled` 메서드는 각각 실행된다.

```text
backend A scheduler
backend B scheduler
backend C scheduler
```

ShedLock은 DB의 `shedlock` 테이블을 이용해 같은 이름의 scheduler lock을 한 서버만 획득하게 한다.

```mermaid
sequenceDiagram
    participant A as Backend A Scheduler
    participant B as Backend B Scheduler
    participant DB as PostgreSQL shedlock

    A->>DB: sourcePayloadRecoveryLock 획득 시도
    B->>DB: sourcePayloadRecoveryLock 획득 시도
    DB-->>A: 획득 성공
    DB-->>B: 획득 실패
    A->>A: recovery scan 실행
    B->>B: 이번 주기 건너뜀
```

ShedLock의 역할은 recovery 후보 조회가 여러 서버에서 불필요하게 중복 실행되는 것을 줄이는 것이다.

하지만 이것만으로 payload 중복 처리는 막지 못한다.

```text
ShedLock
-> scheduler 실행 주체 조정

조건부 UPDATE와 processing token
-> payload 처리 주체 조정
```

ShedLock이 잠시 오작동하거나 lock 만료 후 scheduler가 겹쳐도, payload claim이 최종 방어선이 된다. 이처럼 정확성은 가장 좁은 단위인 payload row에서 보장하고, scheduler lock은 효율을 높이는 보조 수단으로 두는 편이 안전하다.

## 12. SELECT FOR UPDATE SKIP LOCKED 방식과 무엇이 다른가

DB 작업 큐를 구현할 때 다음 SQL도 자주 사용한다.

```sql
SELECT id
FROM jobs
WHERE status = 'READY'
ORDER BY created_at
FOR UPDATE SKIP LOCKED
LIMIT 10;
```

여러 worker가 동시에 조회하면 다른 worker가 잠근 row를 건너뛰고 서로 다른 작업을 가져갈 수 있다.

이 방식은 worker가 DB에서 다음 작업 묶음을 직접 가져가는 pull queue에 잘 맞는다.

Mate의 현재 구조는 event나 recovery가 특정 payload ID를 dispatcher에 제출한다. 따라서 다음 방식이 더 단순하다.

```text
특정 ID를 처리하라는 신호 수신
-> UPDATE ... WHERE id=:id AND 처리 가능 상태
-> 성공한 worker만 처리
```

둘 중 항상 하나가 우월한 것은 아니다.

| 상황 | 적합한 방식 |
|---|---|
| 특정 작업 ID를 이미 알고 있음 | 조건부 `UPDATE ... RETURNING` |
| worker가 READY 작업 여러 개를 직접 가져감 | `FOR UPDATE SKIP LOCKED` |
| 처리량이 매우 크고 전문 broker가 필요함 | Kafka, RabbitMQ, SQS 등 검토 |

## 13. transaction은 어디까지 묶어야 할까

작업 전체를 하나의 긴 transaction으로 묶는 것은 피하는 편이 좋다.

```text
claim
-> JSON parsing
-> 수백 건 변환
-> 여러 테이블 저장
-> 완료
```

파싱처럼 DB와 무관한 계산 동안 transaction을 유지하면 connection과 row lock을 오래 점유한다.

Mate는 큰 흐름을 다음처럼 나눈다.

```text
짧은 transaction 1: claim
transaction 없음: JSON parsing과 변환
짧은 transaction 2: 결과와 실패 기록 저장, token 확인, 완료 상태 변경
```

완료 저장 transaction에서는 현재 token의 row를 `FOR UPDATE`로 다시 확인할 수 있다.

```sql
SELECT *
FROM bid_notice_source_payloads
WHERE id = :id
  AND status = 'PROCESSING'
  AND processing_token = :token
FOR UPDATE;
```

이 확인과 결과 저장, 최종 상태 변경을 같은 transaction에 묶으면 처리권을 잃은 worker가 결과를 반영하는 것을 막을 수 있다.

## 14. claim만으로 결과 중복까지 완전히 막을 수 있을까

아니다. 작업은 실패 후 다시 실행될 수 있도록 설계해야 한다.

예를 들어 worker가 결과 row를 저장한 직후, payload 상태를 `PROCESSED`로 바꾸기 전에 종료될 수 있다.

```text
공고 100건 upsert 성공
-> 서버 종료
-> payload는 여전히 PROCESSING
-> recovery가 재처리
```

재처리 시 같은 결과를 다시 저장하므로 결과 테이블에도 멱등성이 필요하다.

```text
원본 request_key unique
공고 원본 키 unique
공고-지역 자연키 unique
실패 item key unique
INSERT ... ON CONFLICT DO UPDATE
```

따라서 안전한 재처리는 두 층으로 구성된다.

```text
실행 중복 억제
-> DB claim + processing token

재실행 결과 중복 억제
-> unique constraint + upsert + idempotency key
```

분산 시스템에서는 실행을 정확히 한 번만 발생시키는 것보다, 실행이 다시 발생해도 결과가 동일하게 유지되도록 만드는 것이 현실적이다.

## 15. jOOQ 코드로 보면

Mate의 claim은 개념적으로 다음 형태다.

```kotlin
fun claim(command: SourcePayloadClaimCommand): SourcePayloadClaimResult? =
    dsl
        .update(BID_NOTICE_SOURCE_PAYLOADS)
        .set(BID_NOTICE_SOURCE_PAYLOADS.STATUS, PROCESSING.name)
        .set(BID_NOTICE_SOURCE_PAYLOADS.PROCESSING_TOKEN, command.processingToken)
        .set(BID_NOTICE_SOURCE_PAYLOADS.PROCESSING_STARTED_AT, command.claimedAt)
        .set(
            BID_NOTICE_SOURCE_PAYLOADS.PROCESSING_ATTEMPT_COUNT,
            coalesce(BID_NOTICE_SOURCE_PAYLOADS.PROCESSING_ATTEMPT_COUNT, 0).plus(1),
        )
        .where(BID_NOTICE_SOURCE_PAYLOADS.ID.eq(command.sourcePayloadId))
        .and(BID_NOTICE_SOURCE_PAYLOADS.STATUS.eq(RECEIVED.name))
        .returning()
        .fetchOne()
        ?.toClaimResult()
```

호출자는 `null`이면 처리하지 않는다.

```kotlin
val claim = claimService.claim(sourcePayloadId)
    ?: return SourcePayloadProcessResult.skipped(sourcePayloadId)

val parsed = parser.parse(claim.payloadJson)
writer.write(claim, parsed)
```

완료 저장에도 token 조건을 둔다.

```kotlin
dsl
    .update(BID_NOTICE_SOURCE_PAYLOADS)
    .set(BID_NOTICE_SOURCE_PAYLOADS.STATUS, PROCESSED.name)
    .set(BID_NOTICE_SOURCE_PAYLOADS.PROCESSING_TOKEN, null as UUID?)
    .where(BID_NOTICE_SOURCE_PAYLOADS.ID.eq(sourcePayloadId))
    .and(BID_NOTICE_SOURCE_PAYLOADS.STATUS.eq(PROCESSING.name))
    .and(BID_NOTICE_SOURCE_PAYLOADS.PROCESSING_TOKEN.eq(processingToken))
    .execute() == 1
```

`execute() == 1`은 단순 성공 여부가 아니라 **내가 아직 처리권자인 상태에서 완료했는지**를 뜻한다.

## 16. DB constraint도 상태 기계를 지킨다

애플리케이션 코드만 믿으면 버그나 운영 SQL로 잘못된 상태가 저장될 수 있다.

그래서 DB에도 불변식을 둔다.

```sql
CHECK (
    status <> 'PROCESSING'
    OR (
        processing_token IS NOT NULL
        AND processing_started_at IS NOT NULL
    )
)
```

의미는 다음과 같다.

```text
PROCESSING이라면
-> 누가 처리 중인지 token이 반드시 있어야 함
-> 언제 시작했는지 반드시 있어야 함
```

재시도 상태도 마찬가지다.

```sql
CHECK (
    status <> 'RETRY_WAIT'
    OR next_retry_at IS NOT NULL
)
```

DB constraint는 잘못된 상태 조합이 시스템에 오래 남는 것을 조기에 차단한다.

## 17. 실제로 검증해야 할 동시성 테스트

### 17.1 두 worker가 동시에 claim

```text
Given: payload 상태 RECEIVED
When: 두 thread가 같은 ID를 동시에 claim
Then: 성공 결과는 정확히 1개
And: processing_attempt_count = 1
```

단순 mock 테스트보다 실제 PostgreSQL Testcontainers에서 두 connection을 사용해 검증하는 편이 좋다. row lock과 transaction 대기는 실제 DB 동작이기 때문이다.

### 17.2 오래된 worker의 완료 거부

```text
Given: A가 token AAA로 선점
And: B가 stale 작업을 token BBB로 재선점
When: A가 token AAA로 완료 저장
Then: UPDATE 0건
When: B가 token BBB로 완료 저장
Then: UPDATE 1건
```

### 17.3 event와 recovery가 동시에 제출

```text
Given: 같은 payload ID가 event dispatcher와 recovery에 동시에 제출됨
When: 두 실행이 claim
Then: 하나만 처리 수행
```

### 17.4 결과 저장 후 종료와 재처리

```text
Given: 결과 upsert 후 payload 완료 전 서버 종료
When: recovery가 다시 처리
Then: 결과 row가 중복되지 않음
And: payload는 최종 완료 상태가 됨
```

### 17.5 ShedLock이 없어도 정확성 유지

ShedLock은 효율 최적화이므로 recovery scan이 겹쳐도 최종 claim에서 한 worker만 성공해야 한다. 이 성질을 별도로 검증하면 설계 경계가 분명해진다.

## 18. 운영에서 무엇을 관찰해야 할까

다음 지표와 로그가 있어야 장애를 빨리 찾을 수 있다.

```text
상태별 payload 수
- RECEIVED
- PROCESSING
- RETRY_WAIT
- FAILED

처리 시간
- 평균
- p95
- p99

claim 결과
- 성공 횟수
- 중복 제출로 인한 skip 횟수

recovery
- 후보 수
- 다시 제출한 수
- 제출 실패 수
- stale PROCESSING 수

재시도
- attempt 분포
- 최종 FAILED 수
```

특히 다음 상태는 경고 대상이다.

- `RECEIVED`가 정상 event 처리 시간보다 오래 유지됨
- `PROCESSING`이 timeout을 자주 초과함
- 동일 payload의 attempt가 계속 증가함
- recovery 후보 수가 계속 쌓임
- claim skip이 갑자기 급증함

## 19. Mate에 적용된 부분과 남은 부분

### 19.1 일반 공고 원본 처리

일반 공고 원본에는 다음이 구현되어 있다.

- `PROCESSING`, `RETRY_WAIT` 상태
- `processing_token`
- `processing_started_at`
- `processing_attempt_count`
- `next_retry_at`
- 조건부 UPDATE claim
- token 기반 완료 저장
- recovery scheduler
- ShedLock

따라서 여러 backend 인스턴스와 서버 재시작을 고려한 기본 구조를 갖추고 있다.

### 19.2 참가가능지역 원본 처리

참가가능지역은 현재 원본 저장, 비동기 dispatcher, 결과 upsert와 부분 실패 처리는 존재하지만 다음 장치가 아직 없다.

- `PROCESSING` 선점 상태
- `processing_token`
- stale 처리 시각
- recovery 대상 조회
- token을 확인하는 완료 저장

현재는 처리 시작 시 row를 읽어 `RECEIVED`인지 확인한다. 두 서버가 동시에 같은 상태를 읽을 가능성이 있으므로 다중 인스턴스에서 작업 실행 자체를 하나로 제한하지 못한다.

공고-지역 결과의 unique index와 upsert가 중복 결과를 일부 방어하지만, 동일 작업 중복 실행과 상태 경합을 해결하는 claim을 대신하지는 않는다.

따라서 참가가능지역에도 일반 공고 원본 처리의 DB claim/recovery 패턴을 일관되게 적용해야 한다.

## 20. 언제 DB 작업 큐로 충분하고, 언제 broker가 필요할까

DB 기반 방식은 다음 상황에 잘 맞는다.

- 이미 PostgreSQL을 핵심 저장소로 사용함
- 처리량이 아주 크지 않음
- 원본과 처리 상태를 DB에 반드시 남겨야 함
- polling/recovery 지연을 수초 또는 수분 허용 가능
- 운영 복잡도를 낮추고 싶음

다음 상황에서는 message broker를 검토할 수 있다.

- 초당 작업량이 매우 큼
- consumer group을 통한 수평 확장이 중요함
- 작업 전달 지연을 매우 낮춰야 함
- 여러 서비스가 같은 event를 독립적으로 소비함
- 재처리, DLQ, partition ordering 같은 broker 기능이 필요함

broker를 도입해도 DB의 멱등성과 상태 관리는 사라지지 않는다. message는 중복 전달될 수 있기 때문에 consumer는 여전히 idempotency를 갖춰야 한다.

## 21. 자주 헷갈리는 질문

### Q1. PostgreSQL row lock을 직접 선언하지 않았는데 왜 한 worker만 성공하나?

`UPDATE` 자체가 대상 row를 변경하기 위한 lock을 획득한다. 같은 row의 동시 UPDATE는 직렬화되고, 뒤의 UPDATE는 앞 transaction 종료 후 `WHERE` 조건을 다시 판단한다.

### Q2. transaction isolation을 SERIALIZABLE로 올려야 하나?

이 claim 패턴은 일반적으로 PostgreSQL 기본 `READ COMMITTED`에서도 조건부 UPDATE의 row lock과 조건 재평가를 이용할 수 있다. 모든 transaction을 `SERIALIZABLE`로 올리면 충돌과 재시도 비용이 커질 수 있다.

### Q3. ShedLock이 있는데 processing token도 필요한가?

필요하다. ShedLock은 scheduler를 조정하고 processing token은 payload worker의 소유권을 보장한다. 해결 범위가 다르다.

### Q4. claim이 있으면 upsert는 없어도 되나?

아니다. worker가 결과를 저장한 뒤 최종 상태 변경 전에 종료되면 재처리가 발생할 수 있다. 결과 저장도 멱등해야 한다.

### Q5. PROCESSING을 오래 유지하면 DB row lock도 계속 잡혀 있나?

아니다. claim UPDATE transaction이 commit되면 row lock은 풀린다. 이후 `PROCESSING` 상태와 token이 논리적 작업권을 표현한다. 파싱 전체 시간 동안 DB 물리 lock을 잡고 있는 구조가 아니다.

### Q6. 두 worker가 같은 payload를 계산하는 상황은 절대 없나?

정상 claim에서는 하나만 계산한다. 다만 timeout이 너무 짧아 실행 중인 작업을 stale로 오판하면 새로운 worker가 재선점하여 잠시 계산이 겹칠 수 있다. token과 멱등 저장이 최종 결과를 보호한다.

## 22. 면접에서 1분 안에 설명한다면

> 여러 서버가 같은 비동기 작업을 중복 처리하지 않도록 PostgreSQL의 조건부 UPDATE를 작업 claim으로 사용했습니다. `RECEIVED` 상태인 row를 `PROCESSING`으로 바꾸는 UPDATE에 성공한 worker만 처리하며, 같은 row를 동시에 수정하면 PostgreSQL이 row 단위로 직렬화하고 뒤의 UPDATE가 조건을 다시 평가하므로 한 worker만 성공합니다. 각 claim에는 UUID processing token을 발급하고 완료 UPDATE에서도 token을 확인해, timeout 후 재선점된 작업을 이전 worker가 덮어쓰지 못하게 했습니다. 서버 종료나 event 유실로 남은 `RECEIVED`, 오래된 `PROCESSING`, 재시도 시각이 지난 `RETRY_WAIT`은 recovery scheduler가 다시 제출합니다. ShedLock은 여러 인스턴스의 scheduler 중복 실행을 줄이고, 실제 정확성은 payload별 DB claim과 멱등한 upsert가 보장합니다.

## 23. 핵심 정리

DB 기반 비동기 처리에서 중요한 것은 단순히 lock을 거는 것이 아니다.

```text
누가 처리권을 얻는가
처리권을 잃은 worker를 어떻게 막는가
서버가 죽으면 누가 복구하는가
같은 작업이 다시 실행돼도 결과가 안전한가
```

이를 각각 다음 장치로 해결한다.

```text
조건부 UPDATE
-> 한 worker만 claim

processing token
-> 현재 소유자만 완료

processing_started_at + recovery
-> 중단된 작업 복구

ShedLock
-> 여러 서버의 recovery scan 중복 축소

unique constraint + upsert
-> 재실행 결과 멱등성
```

한 문장으로 정리하면 다음과 같다.

> DB를 단순 저장소로만 쓰지 않고, 상태와 소유권을 원자적으로 변경하는 공유 조정 장치로 사용하면 작은 규모의 시스템에서도 별도 message broker 없이 다중 인스턴스 비동기 처리와 장애 복구를 비교적 단순하게 구현할 수 있다.

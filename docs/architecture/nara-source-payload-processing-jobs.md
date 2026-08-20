# 나라장터 원본 처리 Job 아키텍처

## 이 문서를 읽는 법

이 문서는 나라장터 API 원본을 저장한 뒤 비동기로 정규화하는 Mate의 표준 구조를 설명한다.

- 전체 구조와 책임이 궁금하면 `구조를 세 부분으로 나눈 이유`부터 읽는다.
- 동시성과 트랜잭션이 궁금하면 `처리 시간 순서`와 `여러 서버가 같은 Job을 잡을 때`를 읽는다.
- 장애 복구가 궁금하면 `실패와 복구`를 읽는다.
- PostgreSQL 내부 동작까지 공부하려면 [DB 기반 작업 선점과 복구](../study/backend/database-work-claim-and-recovery.md)를 읽는다.

공고 목록, 면허제한, 참가가능지역과 기초금액/A 원문은 이 구조를 공통 처리 기준으로 사용한다. 업종, 첨부파일과 AI 분석도 같은 원칙으로 확장한다.

## 우리가 해결하려는 문제

Mate는 하나의 공고를 추천 가능한 데이터로 만들기 위해 여러 나라장터 API를 호출한다.

```text
공고 목록
면허·업종 제한
참가가능지역
기초금액
첨부파일
향후 추가 API
```

Airflow가 외부 API를 호출해 원본을 backend에 전달하면 backend는 JSON을 파싱하고 도메인 테이블에 반영한다. 여기서 단순히 원본 테이블에 `status` 하나만 두면 다음 책임이 한곳에 섞인다.

- 외부에서 받은 원본을 증거로 보존하는 책임
- 어느 서버가 처리 중인지 관리하는 책임
- 실패한 작업을 재시도하는 책임
- Airflow가 다음 단계로 넘어가도 되는지 알려주는 책임

API 종류가 늘어날 때마다 각 원본 테이블에 token, 시도 횟수, 재시도 시각과 복구 스케줄러를 다시 만들면 처리 규칙이 조금씩 달라진다. 반대로 모든 API 원본을 하나의 거대한 JSON 테이블에 넣으면 도메인별 FK, 제약조건, 보존 정책과 조회가 약해진다.

그래서 Mate는 **실행 제어는 공통화하고 원본은 도메인별로 분리하는 구조**를 사용한다.

## 구조를 세 부분으로 나눈 이유

### 1. 공통 Job은 처리 장부다

`nara_source_payload_processing_jobs`는 다음 질문에 답한다.

- 같은 요청이 이미 접수됐는가?
- 지금 어느 서버가 처리권을 가지고 있는가?
- 몇 번째 시도인가?
- 다음 재시도는 언제 가능한가?
- 전체 몇 건 중 몇 건이 성공하고 실패했는가?
- 처리가 끝났으므로 Airflow가 완료 단계로 넘어가도 되는가?

Job은 작은 제어 데이터만 가진다. 원본 JSON은 넣지 않는다.

### 2. 도메인별 Source Payload는 원본 증거다

API 성격에 맞는 원본 테이블을 각각 유지한다.

```text
bid_notice_source_payloads
bid_notice_license_limit_source_payloads
bid_notice_participation_region_source_payloads
bid_notice_base_amount_source_payloads
industry_source_payloads
향후 attachment_source_payloads 등
```

원본 테이블은 다음을 보존한다.

- 실제 호출한 나라장터 API 종류
- 요청 파라미터
- 응답 JSON
- 수집 시각
- window 수집인지 단건 repair인지
- 해당 API에서만 필요한 원본 식별자

처리 상태, 처리권, 재시도 횟수와 처리 결과 건수는 원본 테이블에 중복 저장하지 않는다. 원본은 증거를, 공통 Job은 실행 상태를 소유한다.

### 3. 정규화 결과는 서비스 데이터다

사용자 조회, 필터, 추천은 원본 JSON을 직접 읽지 않는다.

```text
bid_notices
bid_notice_license_limit_groups
bid_notice_participation_regions
bid_notice_base_amounts
bid_notice_a_values
bid_notice_a_value_components
industries
```

결과 row는 자신을 만든 도메인 원본 ID를 보존한다. 운영자는 결과에서 원본으로 거슬러 올라가 재현할 수 있다.

```mermaid
erDiagram
    NARA_COLLECTION_RUNS ||--o{ NARA_COLLECTION_RUN_OPERATIONS : contains
    NARA_COLLECTION_RUNS ||--o{ NARA_SOURCE_PAYLOAD_PROCESSING_JOBS : groups
    NARA_SOURCE_PAYLOAD_PROCESSING_JOBS ||--o| BID_NOTICE_SOURCE_PAYLOADS : controls
    NARA_SOURCE_PAYLOAD_PROCESSING_JOBS ||--o| LICENSE_LIMIT_SOURCE_PAYLOADS : controls
    NARA_SOURCE_PAYLOAD_PROCESSING_JOBS ||--o| PARTICIPATION_REGION_SOURCE_PAYLOADS : controls
    NARA_SOURCE_PAYLOAD_PROCESSING_JOBS ||--o| BASE_AMOUNT_SOURCE_PAYLOADS : controls
    BID_NOTICE_SOURCE_PAYLOADS ||--o{ BID_NOTICES : produces
    LICENSE_LIMIT_SOURCE_PAYLOADS ||--o{ LICENSE_LIMIT_GROUPS : produces
    PARTICIPATION_REGION_SOURCE_PAYLOADS ||--o{ BID_NOTICE_PARTICIPATION_REGIONS : produces
    PARTICIPATION_REGION_SOURCE_PAYLOADS ||--o{ PARTICIPATION_REGION_FAILURES : records
    BASE_AMOUNT_SOURCE_PAYLOADS ||--o{ BID_NOTICE_BASE_AMOUNTS : updates
    BASE_AMOUNT_SOURCE_PAYLOADS ||--o{ BID_NOTICE_A_VALUES : updates
    BASE_AMOUNT_SOURCE_PAYLOADS ||--o{ BID_NOTICE_A_VALUE_COMPONENTS : produces
```

## 실제 데이터로 보는 분리

Airflow가 10:00~10:29 참가가능지역 API 두 페이지를 가져왔다고 하자.

### Collection Run

```text
id                 200
collection_run_key 20260713_1000_1029
window             10:00 ~ 10:29
status             RUNNING
```

### Processing Job

```text
id                   5001
payload_type         PARTICIPATION_REGION
request_key          pr:200:1
collection_run_id    200
collection_operation PARTICIPATION_REGION
page_no              1
status               RECEIVED
attempt_count        0
```

`request_key`는 중복 접수를 막는 식별자다. 사람이 읽을 수 있는 단서를 포함할 수 있지만 애플리케이션은 문자열을 다시 파싱하지 않는다. 작업 종류, 실행 ID와 페이지는 별도 컬럼을 사용한다.

### Domain Source Payload

```text
id                7001
processing_job_id 5001
source            NARA
operation         참가가능지역조회
request_scope     WINDOW
request_params    {"pageNo": 1, ...}
payload_json      {"response": {"body": ...}}
fetched_at        2026-07-13T10:31:12+09:00
```

`operation`은 실제 외부 API 종류이고 `payload_type`은 backend 처리기를 찾는 값이다. 둘은 비슷해 보여도 책임이 다르다.

### Domain Result

원본 100건 중 99건이 정상이고 1건에 필수값이 없었다고 하자.

```text
bid_notice_participation_regions
-> 정상 99건
-> source_payload_id = 7001

bid_notice_participation_region_failures
-> 실패 1건
-> source_payload_id = 7001
-> item_index = 37
-> raw_item_json 보존

processing job 5001
-> PARTIALLY_PROCESSED
-> item_count = 100
-> succeeded_item_count = 99
-> failed_item_count = 1
-> excluded_item_count = 0
```

WINDOW API 응답에 이번 collection run 밖의 공고 80건이 섞이고 대상 공고 20건을 모두 정상 반영했다면 다음처럼 기록한다.

```text
item_count = 100
succeeded_item_count = 20
failed_item_count = 0
excluded_item_count = 80
status = PROCESSED
```

단순히 `성공 + 실패 <= 원문 수`만 허용하면 차이 80건이 의도적 제외인지 처리 누락인지 알 수 없다. `excluded_item_count`는 원문에는 존재하지만 현재 Job 범위에서 의도적으로 제외한 item을 나타낸다. 요청 범위 자체는 도메인 원본에 두고, Job에는 처리 결과 count만 둔다.

## 공고 목록 조회 기준과 최신성

나라장터 공고 목록 API는 같은 페이지 번호라도 조회 기준에 따라 서로 다른 응답을 돌려준다. Mate는 `inqryDiv`를 다음의 공식 조회 기준으로 해석한다.

```text
등록일시 조회 -> REGISTERED_AT
공고번호 조회 -> BID_NOTICE_NO
변경일시 조회 -> CHANGED_AT
```

API 호출 한 번에서 받은 원문 응답 묶음 하나는 공통 Job 하나와 1:1로 연결한다. 여러 호출의 응답을 한 Job에 합치거나, 한 응답을 여러 Job으로 나누지 않는다. 그래야 요청 파라미터, 응답 JSON, 처리 상태와 처리 결과 건수를 같은 호출 단위로 추적하고 재현할 수 있다.

공고 목록 페이지의 식별에는 collection run, 공고 목록 작업 종류와 페이지 번호뿐 아니라 조회 기준도 포함한다. 예를 들어 같은 run의 `REGISTERED_AT` 1페이지와 `CHANGED_AT` 1페이지는 서로 다른 호출이자 서로 다른 Job이다. 조회 기준을 빼면 한쪽 응답이 다른 쪽의 중복 요청으로 오인되어 저장되지 않을 수 있다.

공고의 식별과 최신성 판단도 분리한다.

```text
공고 식별키       bidNtceNo + bidNtceOrd
원천 데이터 버전  chgDt가 있으면 chgDt, 없으면 rgstDt
수집 시각         fetched_at
```

`bidNtceNo`와 `bidNtceOrd`가 같으면 같은 공고차수다. `chgDt` 또는 `rgstDt`에서 얻은 원천 데이터 버전은 그 공고차수의 어느 내용이 더 최신인지 판단하는 값이다. `fetched_at`은 Mate가 응답을 받은 시각을 기록하는 운영·감사 정보이며 공고의 최신성 기준으로 사용하지 않는다. 늦게 도착한 오래된 응답이 더 최근에 수집됐다는 이유만으로 최신 공고를 덮어쓸 수 있기 때문이다.

공고 저장은 기존 원천 데이터 버전보다 새 버전일 때만 값을 변경한다. 같은 버전이나 오래된 버전은 정상적인 no-op으로 처리한다. 이 비교는 애플리케이션에서만 미리 판단하지 않고 DB의 조건부 갱신에도 포함해, 여러 worker가 순서를 달리해 동시에 처리하더라도 최종적으로 가장 최신 버전만 남게 한다.

## 처리 시간 순서

### 1. 원본 접수

Job과 원본은 하나의 짧은 트랜잭션에서 함께 저장한다.

```text
BEGIN
request_key로 Job insert-if-absent
신규 Job이면 도메인 원본 insert
중복이면 기존 Job과 원본 조회
COMMIT
AFTER_COMMIT 이벤트로 jobId 제출
```

Job 저장에 성공했지만 원본 저장에 실패하면 전체가 rollback된다. queue에는 JSON이 아니라 `jobId`만 들어간다.

### 2. worker의 처리권 선점

worker는 실제 실행을 시작할 때 DB에서 처리권을 가져온다.

```sql
UPDATE nara_source_payload_processing_jobs
SET status = 'PROCESSING',
    processing_token = :token,
    processing_started_at = :now,
    processing_attempt_count = processing_attempt_count + 1
WHERE id = :jobId
  AND 처리_가능한_상태
RETURNING *;
```

row를 돌려받은 worker만 다음 단계로 간다.

### 3. 원본 파싱과 계산

worker는 `payload_type`에 맞는 처리기를 선택한다. 처리기는 `processing_job_id`로 도메인 원본을 찾고 JSON을 파싱한다.

이 단계에서는 긴 DB 트랜잭션을 열지 않는다.

```text
원본 조회
JSON 파싱
payload 종류에 맞는 공고 연결 범위 적용
지역명 매칭 등 도메인 계산
저장할 정상 결과와 실패 목록 준비
```

### 4. 결과 확정

결과를 쓸 때 다시 짧은 트랜잭션을 연다.

```text
BEGIN
Job ID + processing token으로 현재 작업권 확인 및 row lock
도메인 결과 upsert
item failure upsert
Job 최종 상태와 count 저장
COMMIT
```

결과와 최종 상태가 같이 commit되므로 둘 중 하나만 반영되지 않는다.

### 5. Airflow 완료 판단

Airflow는 backend readiness API를 일정 간격으로 확인한다.

```http
GET /internal/v1/nara/collection-runs/{collectionRunId}/operations/{operation}/readiness
```

`BID_NOTICE_LIST`, `LICENSE_LIMIT`, `PARTICIPATION_REGION`, `BASE_AMOUNT`는 같은 응답 계약을 사용한다. 응답에는 원문 요청 수, 처리 중·성공·부분 성공·전체 실패 요청 수, 전체 item 수, 실패 item 수와 `readyToComplete`가 포함된다. `readyToComplete`는 성공 여부가 아니라 모든 비동기 처리가 끝나 최종 판단이 가능한지를 뜻한다.

```text
RECEIVED + PROCESSING + RETRY_WAIT > 0
-> 아직 기다림

pending = 0, FAILED = 0
-> operation complete 호출 가능

FAILED > 0
-> DAG 실패, 운영 복구 대상
```

모든 Job이 terminal이면 전체 실패 Job이 있어도 `readyToComplete=true`일 수 있다. Airflow는 `pendingPayloadCount`와 `failedPayloadCount`를 함께 보고 대기·실패·완료를 구분한다. readiness 조회는 상태를 바꾸지 않는 snapshot이며, 실제 operation complete는 transaction 안에서 상태를 다시 검사한다.

`PARTIALLY_PROCESSED`는 정상 결과와 실패 원본을 모두 보존한 terminal 상태다. Airflow는 완료할 수 있지만 운영 지표에는 부분 실패 수를 남긴다.

원본 저장 HTTP 응답은 정규화 완료를 뜻하지 않는다. Job과 원본이 안전하게 접수됐다는 뜻이며, Airflow는 readiness 결과로 비동기 처리 완료 여부를 판단한다.

## 도메인마다 다른 공고 연결 범위

공통 Job을 사용한다고 모든 payload가 같은 공고 범위를 사용하지는 않는다.

```text
LICENSE_LIMIT / PARTICIPATION_REGION
-> 현재 Collection Run의 기준 공고만 정규화

BASE_AMOUNT / A_VALUE
-> bidNtceNo + bidNtceOrd로 전체 활성 공고에서 연결
```

기초금액은 공고보다 늦게 공개되어 다른 수집 실행에서 발견되거나, 과거 공고를 단건 재확인해서 채울 수 있다. 현재 Run 공고로 제한하면 정상 응답을 범위 밖으로 버리게 된다.

기초금액에서도 `collectionRunId`를 제거하지 않는다. 어떤 실행에서 원문과 Job이 생겼는지 추적하고 BASE_AMOUNT readiness와 operation complete를 집계하는 데 사용한다. 공고 연결 범위와 실행 추적 범위를 분리한 것이다.

기초금액의 공개 상태와 A 정보 획득 상태는 공통 Job 상태에 넣지 않는다. Job은 "이번 원문을 처리했는가"를, 공고별 상태는 "공식 값이 공개되고 완전한가"를 나타낸다. 자세한 내용은 [기초금액 비동기 처리와 운영 흐름](base-amount-processing.md)에서 다룬다.

## 여러 서버가 같은 Job을 잡을 때

서버 A와 B가 동시에 같은 Job을 실행기에 제출할 수 있다. 애플리케이션 메모리 lock은 서버를 넘을 수 없으므로 정확성은 DB가 보장한다.

```text
서버 A UPDATE -> 조건 충족 -> token A와 row 반환
서버 B UPDATE -> A commit 뒤 조건 재확인 -> 이미 PROCESSING -> 0 row
```

서버 A만 처리한다. recovery scheduler와 신규 이벤트가 동시에 같은 Job을 제출해도 같은 원리가 적용된다.

## processing token이 필요한 이유

서버 A가 오랫동안 멈춘 사이 timeout이 지나 서버 B가 같은 Job을 새 token으로 가져갈 수 있다.

```text
A token = aaa, 처리 지연
B token = bbb, stale Job 재선점
B 결과 저장 및 완료
A가 늦게 깨어나 결과 저장 시도
```

A는 자신의 token `aaa`가 현재 Job의 token과 다르므로 결과를 쓸 수 없다. 이 장치가 없으면 오래된 worker가 최신 결과를 덮어쓸 수 있다.

## 실패와 복구

### 같은 원본을 다시 처리해도 고쳐지지 않는 오류

필수 필드 누락이나 형식 오류는 item failure로 기록한다. 정상 item은 살리고 재시도하지 않는다.

- 전부 정상: `PROCESSED`
- 정상과 오류 혼합: `PARTIALLY_PROCESSED`
- item 또는 페이지 오류가 있고 정상 반영 0건: `FAILED`

나라장터가 정상적인 데이터 없음 응답을 보냈고 원본 item 수도 0건이라면 오류가 아니다. 원본 JSON은 그대로 보존하고 Job은 `PROCESSED`로 끝낸다.

### 다시 시도할 가치가 있는 오류

DB 일시 장애나 lock timeout은 정해진 횟수만 다시 시도한다.

```text
남은 시도 있음 -> RETRY_WAIT + next_retry_at
최대 시도 소진 -> FAILED
```

### 처리 도중 서버가 종료된 경우

DB에는 `PROCESSING`, token과 시작 시각이 남는다. 시작 시각이 처리 timeout을 넘으면 공통 recovery scheduler가 다시 제출하고 새 worker가 새 token으로 선점한다.

## 실행기와 DB connection

나라장터 원본 정규화는 고정된 플랫폼 worker와 bounded queue를 사용한다.

```text
worker 4개
queue 100개
queue item은 작은 jobId Runnable
```

queue에서 기다리는 Job은 DB connection을 가지지 않는다. worker가 task를 꺼내 claim하거나 원본을 조회할 때만 connection을 빌린다.

queue가 가득 차면 Job을 실패로 바꾸지 않는다. Job은 `RECEIVED`로 남고 recovery scheduler가 다시 제출한다.

## DB가 보장하는 것과 애플리케이션이 보장하는 것

도메인 원본의 `processing_job_id`에는 UNIQUE, NOT NULL, FK를 둔다.

DB가 보장한다.

- Job이 없는 원본은 저장할 수 없다.
- 한 Job에 같은 도메인 원본이 두 개 연결될 수 없다.
- request key 중복 Job을 만들 수 없다.
- 잘못된 상태와 token 조합을 저장할 수 없다.
- item 분류가 끝난 terminal 처리 결과는 `성공 + 실패 + 제외 = 원문 item 수`를 만족한다.

공통 Job 하나가 여러 도메인 원본 테이블 중 하나와 연결되므로 DB FK만으로 `원본 없는 Job`까지 반대 방향으로 강제하기는 어렵다.

애플리케이션이 보장한다.

- Job과 원본을 하나의 트랜잭션에서 생성한다.
- 원본을 찾지 못한 handler는 Job을 영구 실패로 기록한다.
- orphan 검증 테스트와 운영 점검 쿼리를 둔다.

## 중요한 인덱스

```text
UNIQUE(request_key)

RECEIVED 후보
(status, created_at, id)
WHERE status = 'RECEIVED'

재시도 후보
(status, next_retry_at, id)
WHERE status = 'RETRY_WAIT'

stale 후보
(status, processing_started_at, id)
WHERE status = 'PROCESSING'

Airflow readiness
(collection_run_id, collection_operation, status)
```

원본 JSON을 담은 큰 테이블을 recovery scheduler가 반복해서 훑지 않게 하는 것이 핵심이다.

## 검토했던 대안

### 모든 원본을 하나의 공통 JSON 테이블에 저장

공통 처리 코드는 단순해지지만 도메인별 FK, 필수값, 보존 기간과 조회 최적화가 약해진다. 첨부파일이나 AI 결과처럼 처리 성격이 다른 작업이 추가될수록 공통 테이블이 비대해진다.

### 각 원본 테이블에 처리 상태를 전부 복제

처음 구현은 쉽지만 선점·재시도·복구·readiness 코드가 API 종류마다 반복되고 시간이 지나면 상태 의미가 달라질 위험이 크다.

### 선택한 방식

```text
도메인 원본 테이블은 분리
처리 Job과 복구 원리는 공통화
도메인 처리기는 확장 가능하게 분리
```

현재 요구에 필요한 무결성을 유지하면서 앞으로 API 종류가 늘어날 때 중복을 줄이는 균형점이다.

## 블로그로 정리할 때의 추천 구성

1. 외부 API 원본 저장과 비동기 처리 상태가 섞이면서 생긴 문제
2. 하나의 공통 원본 테이블과 도메인별 상태 복제 대안 비교
3. 공통 Job + 도메인 원본 구조
4. 실제 row가 저장되는 과정
5. `UPDATE ... RETURNING` 동시성 제어
6. processing token과 stale worker
7. 짧은 트랜잭션 경계
8. bounded queue와 DB connection 관계
9. 장애 복구와 부분 성공
10. 테스트로 증명한 불변식과 운영 지표

운영 지표가 쌓이면 실제 처리 시간, 재시도 횟수와 대기열 포화 사례를 예시에 보강한다.

## 관련 문서

- [Source Payload 정책](source-payload-policy.md)
- [Window Collection Run 결정](../decisions/ADR-0005-window-collection-run-pattern.md)
- [Source Payload 부분 성공 결정](../decisions/ADR-0003-source-payload-partial-success.md)
- [DB 기반 작업 선점과 복구](../study/backend/database-work-claim-and-recovery.md)
- [Source Payload 기능 해설](../features/backend/source-payload-normalization.md)
- [공고 기초금액과 A값 도메인](../domain/bid-notice-base-amount.md)
- [기초금액 비동기 처리와 운영 흐름](base-amount-processing.md)

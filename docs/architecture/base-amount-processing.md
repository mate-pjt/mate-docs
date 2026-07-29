# 기초금액 비동기 처리와 운영 흐름

> 이 문서는 MAT-41에서 구현한 backend의 기초금액/A 원문 처리 구조를 설명한다. Airflow DAG의 실제 task 구성은 MAT-42 구현이 끝난 뒤 별도 문서에서 다룬다.

## 한눈에 보기

기초금액 처리는 공고 목록, 면허제한과 참가가능지역이 사용하는 공통 원문 처리 Job 구조를 재사용한다.

```text
나라장터 응답
-> 원문 JSON + 공통 Job 저장
-> HTTP 접수 응답
-> commit 이후 backend worker 실행
-> 공고별 기초금액/A 상태 반영
-> Job 최종 상태 확정
-> readiness 조회
-> complete 또는 failure
```

중요한 차이는 공고 연결 범위다.

```text
면허제한/참가가능지역
-> 현재 Collection Run의 공고에만 반영

기초금액/A
-> bidNtceNo + bidNtceOrd로 전체 활성 공고에서 연결
```

`collectionRunId`는 기초금액에서도 유지한다. 다만 공고를 찾는 필터가 아니라 실행 추적, readiness와 operation 완료 집계에 사용한다.

## 세 종류의 상태를 구분한다

기초금액 흐름에는 서로 다른 세 상태가 있다.

| 상태 | 답하는 질문 | 저장 위치 |
|---|---|---|
| 공통 Job 상태 | 원문 JSON 처리가 끝났는가? 누가 처리 중인가? | `nara_source_payload_processing_jobs` |
| 기초금액/A 업무 상태 | 이 공고의 가격 정보가 공개됐고 완전한가? | `bid_notice_base_amounts`, `bid_notice_a_values` |
| Collection Run operation 상태 | 이번 수집 작업을 완료, 실패 또는 중단했는가? | `nara_collection_run_operations` |

정상 0건 응답을 처리한 Job은 `PROCESSED`다. 그렇다고 특정 공고의 기초금액이 `PUBLISHED`가 되는 것은 아니다.

```text
Job PROCESSED
-> 이번 응답을 오류 없이 처리함

기초금액 UNCHECKED
-> 그 응답에서도 이 공고의 기초금액을 찾지 못함
```

## 저장 구조

```mermaid
flowchart TD
    R["Collection Run / BASE_AMOUNT operation"] --> J["공통 Processing Job"]
    J --> P["기초금액/A Source Payload"]
    P --> F["item 실패 이력"]
    P --> B["공고별 기초금액 현재 상태"]
    P --> A["공고별 A 현재 상태"]
    D["A 구성항목 정의"] --> C["공고별 A 구성항목"]
    A --> C
    P --> C
```

| 테이블 | 책임 |
|---|---|
| `nara_source_payload_processing_jobs` | 멱등 요청, 처리권, 재시도, 처리 건수와 readiness |
| `bid_notice_base_amount_source_payloads` | 요청 조건, 원본 JSON, 조회 시각과 단건 대상 |
| `bid_notice_base_amount_source_payload_failures` | 처리하지 못한 item과 안전한 실패 원인 |
| `bid_notice_base_amounts` | 공고별 현재 기초금액과 재확인 일정 |
| `bid_notice_a_values` | 공고별 A 적용 여부, 획득 상태와 출처별 최신성 |
| `bid_notice_a_value_components` | 승인된 A 구성항목의 공고별 금액 |

## 요청 종류

하나의 원문 테이블이 세 수집 형태를 구분한다.

| 원천 operation | 요청 범위 | 용도 |
|---|---|---|
| `BASE_AMOUNT` | `WINDOW` | 일정 기간에 새로 입력된 기초금액을 묶어서 수집 |
| `BASE_AMOUNT` | `BID_NOTICE` | 미공개 기초금액이나 A 적용 여부를 공고 하나로 재확인 |
| `A_VALUE` | `BID_NOTICE` | 기초금액은 공개됐지만 불완전한 A 구성항목을 복구 |

`A_VALUE`는 기초금액 자체를 변경하지 않는다. A 적용 공고의 빠진 구성항목만 보완한다.

## 원문 접수

Backend는 공통 Job과 원문을 하나의 짧은 트랜잭션에서 저장한다.

```text
Collection Run과 BASE_AMOUNT operation 잠금
-> requestKey로 기존 Job 확인
-> 신규면 Job 저장
-> 원문 JSON 저장
-> commit
-> AFTER_COMMIT 이벤트로 jobId 제출
```

같은 논리 요청이 다시 오면 기존 Job과 원문을 `duplicate=true`로 반환한다. 신규 Job만 worker에 제출한다.

HTTP 성공은 정규화 완료가 아니다. 원문과 Job을 안전하게 접수했다는 뜻이다.

## 비동기 worker 처리

### 1. 처리권 선점

worker는 호출마다 새 UUID token을 지역 변수로 만든다.

```text
Job 601
RECEIVED
-> 조건부 UPDATE
-> PROCESSING, token-A
```

같은 Job을 동시에 받은 다른 worker는 조건부 UPDATE에 실패하고 종료한다.

### 2. 트랜잭션 밖에서 준비

worker는 원문 JSON을 읽고 다음을 준비한다.

- 공고번호와 공고차수 확인
- 기초금액과 관련 금액 파싱
- A 적용 여부와 승인된 구성항목 파싱
- 알려지지 않은 필드 후보 수집
- 정상, 실패, 제외 item 분류

이때 DB 트랜잭션을 오래 열어두지 않는다.

### 3. 짧은 최종 트랜잭션

```text
Job + token 검증과 잠금
-> 공고의 기초금액/A 상태 잠금
-> 최신성 및 충돌 검사
-> 기초금액/A/component 반영
-> item failure와 새 정의 후보 저장
-> 성공/실패/제외 건수 검산
-> Job terminal 상태 확정
-> commit
```

업무 결과와 Job 상태를 같은 트랜잭션에서 확정하므로 "금액은 저장됐는데 Job은 처리 중" 같은 상태를 막는다.

## 공고 연결과 item 분류

WINDOW 응답은 현재 Run 공고 목록으로 제한하지 않는다. 전체 활성 `bid_notices`에서 공고번호와 차수로 연결한다.

단건 응답은 요청 대상과 비교한다.

| 응답 item | 처리 |
|---|---|
| 공고번호와 차수가 모두 일치 | 정상 파싱 또는 item 실패 |
| 공고번호는 같고 차수만 다름 | 의도적 제외 |
| 공고번호가 다름 | API 계약 위반 item 실패 |
| 공고번호 또는 차수를 읽을 수 없음 | item 실패 |

같은 공고번호의 다른 차수만 반환된 단건 응답은 정상 0건으로 본다.

```text
itemCount = 2
succeededItemCount = 0
failedItemCount = 0
excludedItemCount = 2
Job = PROCESSED
```

terminal Job은 항상 다음 등식을 만족해야 한다.

```text
itemCount
= succeededItemCount + failedItemCount + excludedItemCount
```

## 최신성, 충돌과 출처 우선순위

기초금액과 A는 출처별로 최신성을 판단한다.

| 영역 | 최신성 기준 |
|---|---|
| 기초금액 API의 기초금액/A 정보 | `inptDt` |
| A 전용 API 정보 | 원문 `fetched_at` |

같은 출처, 같은 시각, 같은 값은 멱등 처리한다. 같은 출처와 시각인데 공식 값이 다르면 자동으로 하나를 고르지 않고 item 실패로 남긴다.

A 전용 API가 보완한 구성항목은 기초금액 API보다 우선한다. 늦게 도착한 기초금액 응답의 빈 값이 A 전용 API 결과를 지우지 못한다.

알려지지 않은 필드는 현재 A 완성도에 영향을 주지 않는다. `NEEDS_REVIEW` 정의 후보만 만들고 승인 전에는 공고별 component를 생성하지 않는다.

## 재확인 lifecycle

공고를 저장할 때 기초금액의 `next_check_at`을 공고 저장 시각으로 둔다. Backend의 대상 조회 API는 현재 시각이 도래한 공고를 반환한다.

```text
기초금액 UNCHECKED
-> BASE_AMOUNT 단건 대상

A APPLICABILITY_UNKNOWN
-> BASE_AMOUNT 단건 대상

A RECONCILIATION_REQUIRED
-> A_VALUE 단건 대상
```

다음 확인 시각은 서울 달력 날짜를 기준으로 계산한다.

```text
마감 전: 10분 뒤
마감 후 30일까지: 하루 뒤
마감 후 30일째 마지막 확인에도 값 없음: 자동 재확인 종료
```

정상 0건이면 `last_checked_at`과 다음 일정을 갱신한다. item 실패나 네트워크 실패는 확인 성공으로 보지 않으므로 lifecycle을 전진시키지 않는다.

오래된 Job이 늦게 끝나더라도 더 최신 `last_checked_at`과 업무 값을 뒤로 되돌리지 않는다. 자동 재확인이 종료된 뒤 정상 데이터가 발견되면 `PUBLISHED`로 복구할 수 있다.

## Readiness와 operation 완료

BASE_AMOUNT readiness는 현재 Run 공고 수를 보지 않고 공통 Job만 집계한다.

| Job 집계 | `readyToComplete` |
|---|---|
| Job 0건 | `false` |
| pending Job 존재 | `false` |
| 모든 Job terminal | `true` |

`FAILED`도 처리가 끝난 terminal 상태라 readiness는 `true`일 수 있다. 성공 가능하다는 뜻이 아니라 최종 판단을 할 수 있다는 뜻이다.

호출자는 다음처럼 판단한다.

```text
pendingPayloadCount > 0
-> 대기

failedPayloadCount > 0
-> complete를 호출하지 않고 failure 호출

pending = 0, failed = 0, readyToComplete = true
-> complete 호출
```

complete는 같은 트랜잭션에서 Job 상태와 처리 건수 등식을 다시 검사한다. Job이 없거나 pending 또는 FAILED Job이 있으면 완료를 거부한다.

완료 snapshot은 다음 값을 저장한다.

```text
source_payload_count = Job 수
total_count = 전체 item 수
fetched_count = 성공 item 수
```

부분 성공 Job이 있으면 operation은 `PARTIALLY_FAILED`, 모두 정상 또는 의도적 제외면 `COMPLETED`가 된다.

## 공통 failure와 후속 작업 종료

수집 작업이 끝까지 성공하지 못하면 failure API가 최초 실패 operation과 후속 operation을 하나의 트랜잭션에서 닫는다.

명시적인 작업 순서는 다음과 같다.

```text
BID_NOTICE_LIST
-> LICENSE_LIMIT
-> PARTICIPATION_REGION
-> BASE_AMOUNT
```

| 후속 operation | 의미 |
|---|---|
| `SKIPPED` | 선행 실패 때문에 시작하지 않았고 활성 Job도 없음 |
| `ABORTED` | 이미 시작됐거나 활성 Job이 있어 Run 진행만 중단 |

오류 코드와 안전한 요약은 최초 `FAILED` operation에만 저장한다. `SKIPPED`와 `ABORTED`는 직접 실패 원인이 아니므로 오류를 복제하지 않는다.

ABORTED operation의 기존 worker를 강제 취소하지 않는다.

```text
operation = ABORTED
-> 기존 worker는 token 계약대로 결과 저장 가능
-> Job은 terminal 상태까지 진행 가능
-> operation과 Run은 다시 열리지 않음
```

이미 수집한 데이터를 최대한 보존하면서 Airflow 실행 상태는 확실히 닫기 위한 선택이다.

## 트랜잭션과 잠금 순서

외부 API 호출과 JSON 파싱 중에는 DB 트랜잭션을 열지 않는다.

일반 원문 처리의 잠금 순서는 다음과 같다.

```text
Collection Run
-> Collection Run operation
-> processing Job
-> 도메인 결과
```

A 구성항목 승인과 재처리는 별도 공통 순서를 사용한다.

```text
구성항목 정의 ID 오름차순
-> 재처리 요청 ID 오름차순
-> 공고별 A 상태 ID 오름차순
-> 공고별 component ID 오름차순
```

승인은 정의부터 잠그고 재처리는 요청부터 잠그는 식으로 순서가 엇갈리면 서로 상대방의 잠금을 기다리는 교착 상태가 생길 수 있다. 모든 경로가 같은 순서를 사용해 이 순환 대기를 막는다.

## Backend internal API

| API | 책임 |
|---|---|
| `POST /internal/v1/nara/bid-notice-base-amounts/source-payloads` | 기초금액/A 원문과 공통 Job 접수 |
| `GET /internal/v1/nara/bid-notices/base-amount-collection-targets` | 단건 재확인 대상 조회 |
| `GET /internal/v1/nara/collection-runs/{runId}/operations/BASE_AMOUNT/readiness` | 비동기 Job 완료 여부와 실패 수 조회 |
| `POST /internal/v1/nara/collection-runs/{runId}/operations/BASE_AMOUNT/complete` | BASE_AMOUNT operation 최종 완료 |
| `POST /internal/v1/nara/collection-runs/{runId}/operations/{operation}/failure` | 최초 실패와 후속 operation 종료 |
| `GET /internal/v1/nara/a-value-component-definitions?reviewStatus=NEEDS_REVIEW` | 새 A 후보 조회 |
| `POST /internal/v1/nara/a-value-component-definitions/{id}/approval` | 정의 승인과 재처리 요청 생성 |
| `POST /internal/v1/nara/a-value-component-definitions/{id}/rejection` | A와 무관한 후보 거절 |

## 운영 실패 상황

| 상황 | 처리 |
|---|---|
| ingest 전에 네트워크 실패 | Backend 업무 상태 변경 없음 |
| Job 접수 후 dispatcher 제출 실패 | Job은 `RECEIVED`에 남고 recovery가 다시 제출 |
| worker 처리 중 서버 종료 | stale `PROCESSING` Job을 새 token으로 재선점 |
| 일부 item 형식 오류 | 정상 결과 보존, 실패 item 기록, Job `PARTIALLY_PROCESSED` |
| 페이지 전체 처리 실패 | Job `FAILED`, operation complete 금지 |
| 정상 0건 | Job `PROCESSED`, 공고 상태는 재확인 정책에 따라 유지 |
| 오래된 응답이 늦게 도착 | 최신 업무 값과 재확인 일정을 뒤로 되돌리지 않음 |
| A 신규 필드 발견 | 현재 결과에 자동 적용하지 않고 검토 후보만 생성 |
| failure 이후 기존 worker 완료 | 데이터와 Job 결과는 보존하되 operation과 Run은 다시 열지 않음 |

## 현재 구현 경계

MAT-41에서 Backend의 저장, 비동기 처리, 재확인 대상, readiness, complete, failure와 조회 모델은 구현됐다.

Airflow의 실제 WINDOW 수집 주기, 단건 재확인 task, readiness Sensor와 failure 호출 연결은 MAT-42 범위다. 이 문서는 구현되지 않은 DAG를 현재 운영 흐름처럼 설명하지 않는다.

## 관련 문서

- [공고 기초금액과 A값 도메인](../domain/bid-notice-base-amount.md)
- [나라장터 원본 처리 Job 아키텍처](nara-source-payload-processing-jobs.md)
- [ADR-0005 Window 기반 보강 수집과 Collection Run 사용](../decisions/ADR-0005-window-collection-run-pattern.md)
- [ADR-0006 Backend 비동기 Source Payload 처리 Job 사용](../decisions/ADR-0006-backend-owned-async-source-payload-processing.md)
- [ADR-0007 A 구성항목 정의를 테이블과 승인 절차로 관리](../decisions/ADR-0007-a-value-component-governance.md)

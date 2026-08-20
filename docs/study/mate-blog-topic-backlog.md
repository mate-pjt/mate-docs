# Mate 블로그 글감 백로그

Mate를 개발하며 직접 마주친 문제, 설계 판단, 구현 경험과 학습 내용을 짧은 글 시리즈로 남기기 위한 목록이다.

이 목록은 개발 순서를 그대로 옮긴 작업 일지가 아니다. 하나의 글에는 하나의 핵심 질문만 담고, 독자가 5~8분 안에 읽을 수 있는 분량을 기본으로 한다.

## 우선순위와 상태

### 우선순위

- `P0`: 분류와 관계없이 반드시 기록한다. Mate의 설계 수준과 문제 해결 과정을 가장 잘 보여주는 글이다.
- `P1`: 실무 판단이나 재발 가능성이 큰 문제다. 기억이 선명할 때 우선 작성한다.
- `P2`: 학습 가치가 높거나 다른 글을 보완하는 주제다. 긴 글 사이에 짧은 글로 작성한다.

### 상태

- `IDEA`: 글감만 정리된 상태
- `DRAFT`: 초안 작성 중
- `REVIEW`: 사용자 피드백 반영 중
- `READY`: 게시 가능한 원고
- `PUBLISHED`: 게시 완료

## 글 작성 원칙

모든 글에 같은 목차를 강제하지는 않지만, 가능한 한 다음 흐름을 유지한다.

```text
실제 문제
-> 처음 생각한 방식
-> 발견한 한계
-> 가능한 대안
-> 현재 조건에서 선택한 방법과 이유
-> 실제 구현 흐름
-> 검증 또는 문제 해결 과정
-> 남은 한계
```

- 기술 자체보다 Mate에서 왜 필요했는지 먼저 설명한다.
- 선택한 방법뿐 아니라 기각한 방법과 이유도 기록한다.
- 성공한 결과만 쓰지 않고, 테스트와 리뷰에서 발견한 잘못도 기록한다.
- 핵심 흐름을 증명하는 코드, SQL, 로그만 사용한다.
- `실무 정답`, `베스트 프랙티스`라고 일반화하지 않고 현재 규모와 제약을 명시한다.
- 구현되지 않은 미래 계획은 현재 구현처럼 표현하지 않는다.

---

## P0. 반드시 기록할 글

아래 글은 Mate의 핵심 설계와 문제 해결 방식을 가장 잘 보여준다. 분야별 글보다 먼저 관리한다.

| ID | 상태 | 제안 제목 | 핵심 질문과 내용 |
|---|---|---|---|
| BLOG-001 | DRAFT | 처리 결과가 하나 부족한데 왜 알 수 없었을까 (local draft path: blog/base-amount-target-snapshot.md) | 기초금액 재확인 대상 37건 중 성공 원문 35건, 외부 호출 실패 1건, 미도착 1건을 구분하기 위해 Run별 Target Snapshot을 도입한 이유 |
| BLOG-002 | DRAFT | 두 서버가 같은 작업을 가져가도 한 번만 처리하는 방법 (local draft path: blog/database-conditional-claim.md) | 조건부 UPDATE 기반 DB Claim, row lock, 한 Worker만 처리권을 얻는 과정 |
| BLOG-003 | DRAFT | Processing Token으로 늦게 끝난 Worker를 막은 이유 (local draft path: blog/processing-token-stale-worker.md) | Timeout 후 새 Worker가 재선점했을 때 이전 Worker의 늦은 결과를 거부하는 방법 |
| BLOG-004 | DRAFT | 원문 JSON과 Processing Job을 왜 분리했을까 (local draft path: blog/source-payload-job-domain-separation.md) | 원문은 증거, Job은 실행 장부, 도메인 테이블은 서비스 데이터라는 책임 분리 |
| BLOG-005 | DRAFT | 긴 트랜잭션 없이 비동기 결과를 원자적으로 저장하기 (local draft path: blog/short-transactions-async-finalization.md) | 짧은 선점 트랜잭션, 트랜잭션 밖 파싱, 짧은 결과 확정 트랜잭션의 경계 |
| BLOG-006 | DRAFT | 페이지 100건 중 2건이 실패하면 98건도 버려야 할까 (local draft path: blog/source-payload-partial-processing.md) | Item 단위 실패 보존, `PARTIALLY_PROCESSED`, 페이지 전체 실패와의 차이 |
| BLOG-007 | DRAFT | Airflow Pool로 외부 API 호출을 제한했더니, 긴급 작업이 밀릴 수 있었습니다 (local draft path: blog/airflow-pool-priority.md) | 공용 Pool의 동시 실행 제한과 수동·정기·자동 재확인 Task의 Priority 설계 |
| BLOG-008 | DRAFT | Airflow Sensor에서 sleep 반복문을 사용하지 않은 이유 (local draft path: blog/airflow-reschedule-sensor.md) | 작은 Airflow 서버에서 Worker를 점유하지 않는 `reschedule` Sensor 선택 |
| BLOG-009 | DRAFT | Dynamic Task Mapping 입력이 0개면 완료 Task가 사라진다 (local draft path: blog/airflow-zero-length-mapping-trigger-rule.md) | 정상적인 1페이지 실행에서 `SKIPPED`가 전파된 문제와 Trigger Rule 수정 |
| BLOG-010 | DRAFT | 오래된 공고 응답이 최신 데이터를 덮어쓰지 못하게 하기 (local draft path: blog/bid-notice-source-freshness.md) | `chgDt`, `rgstDt`, `sourceVersionAt`과 조건부 UPDATE를 이용한 최신성 보호 |
| BLOG-011 | DRAFT | 모든 테스트가 통과했는데 정책은 틀릴 수 있다 (local draft path: blog/passing-tests-can-freeze-wrong-policy.md) | 잘못된 구현에 테스트 기대값을 맞추면 테스트가 결함을 고정한다는 경험 |
| BLOG-012 | DRAFT | 설계·구현·테스트·리뷰·Inspect를 분리한 이유 (local draft path: blog/ai-development-workflow-separation.md) | AI 협업에서 각 단계가 같은 결론을 반복하지 않고 독립적으로 검증하게 만든 과정 |

### 첫 작성 추천

`BLOG-001`부터 작성한다. 가장 최근 구현이라 맥락이 선명하고, 구체적인 숫자만으로 비동기 작업의 미도착 문제를 쉽게 설명할 수 있다.

---

## 설계와 동시성

### P1

| ID | 상태 | 제안 제목 | 핵심 질문과 내용 |
|---|---|---|---|
| BLOG-013 | DRAFT | 메모리 대기열이 있는데 DB Job도 필요한 이유 (local draft path: blog/memory-queue-and-database-job.md) | 빠른 실행 통로와 서버 종료 후에도 남는 영속 처리 장부의 차이 |
| BLOG-014 | DRAFT | ShedLock만으로 중복 처리를 막을 수 없는 이유 (local draft path: blog/shedlock-claim-processing-token.md) | Scheduler 중복 실행 감소, DB Claim, Processing Token이 각각 해결하는 문제 |
| BLOG-015 | DRAFT | Readiness 조회와 Complete 명령을 분리한 이유 (local draft path: blog/readiness-query-vs-complete-command.md) | 현재 상태 Snapshot과 잠금 후 최종 상태를 변경하는 권위 경계의 차이 |
| BLOG-016 | DRAFT | Request Key로 비동기 수집 요청을 멱등하게 만들기 (local draft path: blog/request-key-idempotent-ingestion.md) | Backend 저장 후 응답 유실, 중복 전송, 같은 키의 계약 불일치 처리 |
| BLOG-017 | DRAFT | Collection Run, Operation, Processing Job은 무엇이 다른가 (local draft path: blog/collection-run-operation-processing-job.md) | 전체 수집 실행, 업무 단계, 원문 요청 한 건의 상태 책임 구분 |
| BLOG-018 | DRAFT | 조회와 저장 사이의 틈을 없애는 방법 (local draft path: blog/atomic-target-selection-and-run-creation.md) | Backend가 재확인 대상 선택, Run 생성, Snapshot 저장을 한 트랜잭션으로 수행한 이유 |
| BLOG-019 | DRAFT | 부분 실패와 누락은 왜 다른 상태인가 (local draft path: blog/partial-failure-vs-missing-result.md) | 성공 원문, 외부 호출 실패, 미도착을 분리하고 완료 상태를 계산한 방법 |
| BLOG-020 | DRAFT | 오류 재시도와 업무 재확인은 다르다 (local draft path: blog/retry-vs-business-recheck.md) | HTTP Retry, Processing Job Retry, 기초금액 미공개 Backoff의 책임 구분 |

### P2

| ID | 상태 | 제안 제목 | 핵심 질문과 내용 |
|---|---|---|---|
| BLOG-021 | DRAFT | 비동기 접수 응답은 무엇을 보장해야 할까 (local draft path: blog/async-ingestion-response-contract.md) | HTTP 성공이 정규화 완료가 아니라 Job과 원문 JSON의 안전한 접수를 뜻하는 이유 |
| BLOG-022 | DRAFT | 대기열이 가득 차도 HTTP 접수를 실패시키지 않은 이유 (local draft path: blog/queue-rejection-keeps-received-job.md) | Job을 `RECEIVED`로 남기고 Recovery Scheduler가 다시 제출하게 한 판단 |
| BLOG-023 | DRAFT | 완료 상태와 처리 종료 상태는 같은가 (local draft path: blog/terminal-state-is-not-success.md) | `FAILED`도 Terminal이지만 업무 성공은 아니라는 상태 모델링 |
| BLOG-024 | DRAFT | 서버 재배포 중 PROCESSING 작업을 어떻게 복구할까 (local draft path: blog/recover-processing-job-after-deployment.md) | 소유자가 사라진 처리권, stale timeout, 재선점과 시도 횟수 보존 |

---

## Airflow와 외부 API 수집

### P1

| ID | 상태 | 제안 제목 | 핵심 질문과 내용 |
|---|---|---|---|
| BLOG-025 | DRAFT | 페이지마다 Sensor를 만들지 않은 이유 (local draft path: blog/airflow-operation-level-sensor.md) | 여러 페이지 Job을 Backend가 Operation 단위로 집계하고 Sensor는 하나만 둔 구조 |
| BLOG-026 | DRAFT | 나라장터 원문 JSON을 Airflow XCom에 넣지 않은 이유 (local draft path: blog/airflow-xcom-metadata-only.md) | XCom에는 작은 제어 정보만 두고 원문은 Backend에 보존한 이유 |
| BLOG-027 | DRAFT | 나라장터 호출 수를 모든 DAG에서 함께 제한하는 방법 (local draft path: blog/airflow-shared-nara-api-pool.md) | DAG별 동시성 설정과 외부 시스템 단위의 공용 Airflow Pool 차이 |
| BLOG-028 | DRAFT | HTTP 200인데 실패일 수 있는 공공 API 처리 (local draft path: blog/http-200-business-error.md) | HTTP 상태와 나라장터 `resultCode`를 함께 해석하는 오류 분류 |
| BLOG-029 | DRAFT | 재시도 가능한 오류와 즉시 실패할 오류 구분하기 (local draft path: blog/retryable-vs-permanent-remote-error.md) | Timeout·429·5xx와 인증·입력 오류를 다르게 처리한 방법 |
| BLOG-030 | DRAFT | 깨진 응답도 먼저 저장해야 했던 이유 (local draft path: blog/preserve-invalid-response-before-validation.md) | `totalCount` 검증 전에 원문을 보존하여 장애 당시 증거를 잃지 않게 한 판단 |
| BLOG-031 | DRAFT | Catchup, Overlap, Backfill은 같은 기능이 아니다 (local draft path: blog/airflow-catchup-overlap-backfill.md) | 일시 실패, 시간 경계 누락, 과거 Window 전체 누락을 복구하는 서로 다른 장치 |
| BLOG-032 | DRAFT | 자동 재확인, 정기 수집, 수동 복구를 DAG로 나눈 이유 (local draft path: blog/split-airflow-dags-by-purpose.md) | 실행 목적과 우선순위, 실패 처리 방식이 다른 흐름을 분리한 설계 |
| BLOG-082 | DRAFT | 개찰은 끝났는데 낙찰자는 아직 없다: 공개 시점이 다른 결과를 수집하는 방법 (local draft path: blog/bid-result-delayed-award-recheck.md) | 개찰 완료와 최종 낙찰 공개 시점이 달라 한 DagRun의 수명과 업무 재확인 수명을 분리한 설계 |

### P2

| ID | 상태 | 제안 제목 | 핵심 질문과 내용 |
|---|---|---|---|
| BLOG-033 | DRAFT | Airflow에서 retries=2는 총 몇 번 실행될까 (local draft path: blog/airflow-retries-total-attempts.md) | 최초 시도와 재시도 횟수, 지수 Backoff를 읽는 방법 |
| BLOG-034 | DRAFT | Poke Sensor보다 Reschedule Sensor가 항상 좋은가 (local draft path: blog/poke-vs-reschedule-sensor.md) | 짧은 대기와 긴 대기에서 Worker 점유와 Scheduling 비용 비교 |
| BLOG-035 | DRAFT | HTTP Client와 Task 경계 중 어디에서 로그를 남길까 (local draft path: blog/http-client-vs-task-boundary-logging.md) | Client는 오류를 분류하고 Task 경계에서 구조화 로그를 한 번만 기록한 이유 |
| BLOG-036 | DRAFT | Airflow Task Priority는 선점형 우선순위가 아니다 (local draft path: blog/airflow-priority-is-not-preemptive.md) | 이미 실행 중인 Task는 유지하고 빈 Pool Slot의 다음 작업만 선택한다는 의미 |

---

## DB와 도메인 모델링

### P1

| ID | 상태 | 제안 제목 | 핵심 질문과 내용 |
|---|---|---|---|
| BLOG-037 | DRAFT | INSERT DO NOTHING 후 UPDATE를 나눈 이유 (local draft path: blog/insert-do-nothing-then-update.md) | 실제 영향 행 수로 `inserted`, `updated`, `unchanged`를 구분한 방법 |
| BLOG-038 | DRAFT | 같은 공고와 같은 시각인데 내용이 다르면 무엇을 믿을까 (local draft path: blog/same-key-same-version-conflict.md) | 배열 마지막 값을 선택하지 않고 원문 계약 모순으로 처리한 이유 |
| BLOG-039 | DRAFT | NULL이 포함된 Unique Key로 재처리 중복 막기 (local draft path: blog/null-unique-reprocessing-index.md) | `COALESCE` Expression Index와 Soft Delete 조건을 조합한 참가가능지역 제약 |
| BLOG-040 | DRAFT | 과거 지역명을 현재 이름으로 덮어쓰지 않은 이유 (local draft path: blog/historical-region-exact-match.md) | 저장 시 과거 지역에 Exact Match하고 검색 시 현재 지역에서 과거 지역으로 확장하는 원칙 |
| BLOG-041 | DRAFT | 원문 페이지 수와 실제 처리 건수가 다른 이유 (local draft path: blog/page-item-count-vs-run-scope.md) | 현재 Run 범위 밖 Item을 실패로 세지 않고 제외하는 정책 |
| BLOG-042 | DRAFT | 기초금액은 왜 현재 공고 Run으로 제한하지 않았을까 (local draft path: blog/base-amount-not-limited-to-current-run.md) | 공고 등록과 기초금액 공개 시점이 달라 이전 Run 공고도 재확인해야 하는 도메인 차이 |
| BLOG-043 | DRAFT | 성공 원문과 외부 API 실패를 같은 실패 수로 세지 않은 이유 (local draft path: blog/separate-failure-counts-by-stage.md) | Item 처리 실패, 외부 호출 실패, 미도착의 장애 지점을 구분하는 집계 |

### P2

| ID | 상태 | 제안 제목 | 핵심 질문과 내용 |
|---|---|---|---|
| BLOG-044 | DRAFT | Soft Delete와 Unique Constraint를 함께 설계하는 방법 (local draft path: blog/soft-delete-partial-unique-index.md) | 삭제된 이력을 보존하면서 활성 데이터의 중복만 막는 Partial Unique Index |
| BLOG-045 | DRAFT | 지역 이름 행의 유일성 기준은 무엇이어야 할까 (local draft path: blog/region-name-uniqueness.md) | 같은 지역·같은 정규화 이름을 출처별로 중복 저장하지 않기로 한 판단 |
| BLOG-046 | DRAFT | Job 한 건은 공고 한 건이 아니다 (local draft path: blog/job-is-not-one-bid-notice.md) | API 페이지 원문, Item, 정규화 Row, 실패 Row의 단위를 구분하는 방법 |

---

## 트러블슈팅과 재발 방지

### P1

| ID | 상태 | 제안 제목 | 핵심 질문과 내용 |
|---|---|---|---|
| BLOG-047 | DRAFT | sleep과 future.isDone으로 DB 잠금을 검증하면 안 되는 이유 (local draft path: blog/false-positive-lock-test.md) | 두 번째 작업이 시작되지 않아도 통과할 수 있는 동시성 테스트의 거짓 양성 |
| BLOG-048 | DRAFT | HTTP 비동기 테스트가 정말 비동기를 검증하게 만들기 (local draft path: blog/async-http-boundary-latch-test.md) | Worker를 Latch로 멈추고 HTTP 응답이 먼저 반환되는지 확인한 방법 |
| BLOG-049 | DRAFT | Airflow 초기화 컨테이너만 Plugin을 찾지 못했던 이유 (local draft path: blog/docker-compose-service-volume-override.md) | Compose의 Service별 Volume 덮어쓰기와 공통 설정 유지 문제 |
| BLOG-050 | DRAFT | 깨끗한 환경에서만 실패한 테스트 (local draft path: blog/environment-dependent-airflow-tests.md) | 외부 `MATE_BACKEND_BASE_URL` 환경변수에 의존했던 테스트 격리 결함 |
| BLOG-051 | DRAFT | Migration이 성공해도 Seed 데이터가 빠질 수 있다 (local draft path: blog/migration-seed-row-count-validation.md) | `JOIN` 기반 Seed Insert가 조용히 Row를 누락할 수 있어 기대 건수 검증이 필요한 이유 |
| BLOG-052 | DRAFT | 비동기 예외를 로그만 남기면 Job이 멈출 수 있다 (local draft path: blog/async-dispatch-failure-recovery.md) | Dispatcher 실패 후 `RECEIVED` 복구 경로가 필요했던 이유 |

### P2

| ID | 상태 | 제안 제목 | 핵심 질문과 내용 |
|---|---|---|---|
| BLOG-053 | DRAFT | Python에서 True가 정수 1로 인정된 입력 검증 오류 (local draft path: blog/python-bool-is-int-validation.md) | `bool`이 `int`의 하위 타입이라 양의 정수 검증을 우회한 문제 |
| BLOG-054 | DRAFT | Kotlin Companion 때문에 Coverage가 실패한 이유 (local draft path: blog/kotlin-companion-jacoco-coverage.md) | 자동 생성 클래스와 전역 Coverage 제외 대신 코드 구조를 정리한 판단 |
| BLOG-055 | DRAFT | 문서의 상태 설명과 실제 코드가 달랐던 문제 (local draft path: blog/documentation-state-drift.md) | Enum·KDoc의 작은 불일치가 운영 의미를 혼란스럽게 만드는 과정 |

---

## 테스트와 AI 개발 Workflow

### P1

| ID | 상태 | 제안 제목 | 핵심 질문과 내용 |
|---|---|---|---|
| BLOG-056 | DRAFT | Mock 테스트로 DB 동시성을 증명할 수 없는 이유 (local draft path: blog/real-postgresql-concurrency-tests.md) | 조건부 Claim, Row Lock, Unique Index를 실제 PostgreSQL로 검증한 이유 |
| BLOG-057 | DRAFT | 테스트 담당에게 테스트 목록을 미리 주지 않은 이유 (local draft path: blog/independent-test-workflow.md) | 구현자의 편향 없이 계약과 Diff를 보고 반례를 찾게 한 Workflow |
| BLOG-058 | DRAFT | 실행되지 않는 Slice는 완성된 Slice가 아니다 (local draft path: blog/executable-vertical-slice.md) | Controller만 있고 Bean이 없거나 Migration 후 컴파일되지 않는 Slice 경계 문제 |
| BLOG-059 | DRAFT | Expand–Migrate–Contract는 언제 나누어야 할까 (local draft path: blog/expand-migrate-contract-deployment.md) | 운영 데이터와 Rolling Deployment 유무에 따라 Migration 단계를 조정한 판단 |
| BLOG-060 | DRAFT | Review와 Inspect를 따로 둔 이유 (local draft path: blog/review-vs-inspect-workflow.md) | 변경 코드의 결함 검토와 저장소 전체 실행 환경 검증의 차이 |
| BLOG-061 | DRAFT | AI가 작성한 코드를 사람은 어디까지 이해해야 할까 (local draft path: blog/how-much-ai-code-to-understand.md) | 모든 줄을 직접 작성하는 것과 핵심 불변식·실패 경로를 설명할 수 있는 것의 균형 |

### P2

| ID | 상태 | 제안 제목 | 핵심 질문과 내용 |
|---|---|---|---|
| BLOG-062 | DRAFT | 설계 문서에 테스트 시나리오를 적지 않기로 한 이유 (local draft path: blog/design-contract-not-test-scenarios.md) | 올바른 동작 계약과 테스트 구현 목록을 구분해 독립 검증을 유지한 과정 |
| BLOG-063 | DRAFT | 기능별 Package 구조로 공통 Job 코드를 재구성한 이유 (local draft path: blog/package-by-feature-refactoring.md) | 계층별로 흩어진 코드를 업무별로 읽기 쉽게 재배치한 리팩터링 |
| BLOG-064 | DRAFT | 테스트를 통과시키기 위해 기대값을 바꾸면 안 되는 이유 (local draft path: blog/do-not-change-expectation-to-pass.md) | 승인된 계약, Production 코드, 기존 테스트가 충돌할 때 판단 순서 |

---

## 학습 정리

학습 글은 프로젝트 경험을 이해하는 데 필요한 내부 동작을 정리한다. 단순 정의보다 Mate에서 실제로 헷갈렸던 질문과 연결한다.

### P1

| ID | 상태 | 제안 제목 | 핵심 질문과 내용 |
|---|---|---|---|
| BLOG-065 | DRAFT | 트랜잭션은 왜 DB Connection을 계속 점유할까 (local draft path: blog/transaction-holds-db-connection.md) | Transaction, JDBC Connection, Thread의 관계와 Long Transaction 문제 |
| BLOG-066 | DRAFT | 비동기 처리와 Non-blocking I/O는 같은 말인가 (local draft path: blog/async-vs-nonblocking-io.md) | Platform Thread, Virtual Thread, Coroutine, Connection 점유의 차이 |
| BLOG-067 | DRAFT | Thread Pool과 DB Connection Pool 크기를 함께 봐야 하는 이유 (local draft path: blog/thread-pool-vs-connection-pool.md) | Worker 수가 Connection 수보다 많을 때 생기는 대기와 서비스 요청과의 경쟁 |
| BLOG-068 | DRAFT | DB Row Lock과 애플리케이션 Lock의 차이 (local draft path: blog/db-row-lock-vs-application-lock.md) | 여러 서버에서 공유 가능한 잠금과 한 JVM 안에서만 유효한 잠금 |
| BLOG-069 | DRAFT | AFTER_COMMIT 이벤트는 왜 필요할까 (local draft path: blog/after-commit-event.md) | Transaction Rollback 전에 Worker가 원문을 읽는 문제를 막는 방식 |
| BLOG-070 | DRAFT | REQUIRES_NEW는 언제 사용해야 할까 (local draft path: blog/requires-new-finalization.md) | 외부 처리와 분리된 짧은 결과 확정 Transaction의 의미와 주의점 |

### P2

| ID | 상태 | 제안 제목 | 핵심 질문과 내용 |
|---|---|---|---|
| BLOG-071 | DRAFT | jOOQ는 ORM인가 SQL Builder인가 (local draft path: blog/jooq-sql-builder-vs-orm.md) | jOOQ, JDBC Driver, PostgreSQL의 역할과 Mate가 JPA 대신 선택한 이유 |
| BLOG-072 | DRAFT | Testcontainers는 Mock DB가 아니다 (local draft path: blog/testcontainers-real-database.md) | 실제 PostgreSQL Container가 실행되고 Migration과 SQL을 검증하는 과정 |
| BLOG-073 | DRAFT | 구조화 로그와 JSON 로그는 무엇이 다른가 (local draft path: blog/structured-log-vs-json-log.md) | 공통 필드, MDC, Encoder, 로그 수집 시스템의 역할 구분 |
| BLOG-074 | DRAFT | Airflow DAG Run, Task Instance, Mapped Task의 차이 (local draft path: blog/airflow-dagrun-taskinstance-mappedtask.md) | 하나의 DAG 실행 안에서 페이지 Task가 확장되는 실제 단위 |
| BLOG-075 | DRAFT | XCom은 메시지 큐나 원문 저장소가 아니다 (local draft path: blog/xcom-is-not-message-queue.md) | Task 간 Metadata 전달과 대용량 Payload 저장의 차이 |
| BLOG-076 | DRAFT | PostgreSQL에서 NULL과 Unique Constraint는 어떻게 동작할까 (local draft path: blog/postgresql-null-unique.md) | NULL끼리 동일하지 않다고 보는 기본 Unique 동작과 해결 방법 |
| BLOG-077 | DRAFT | Fencing Token은 무엇이고 UUID Token과 무엇이 다른가 (local draft path: blog/fencing-token-vs-uuid-token.md) | 증가하는 세대 번호와 임의 소유권 Token의 차이, 현재 Mate 선택의 한계 |
| BLOG-078 | DRAFT | MVCC 내부 컬럼에 업무 로직을 의존하면 안 되는 이유 (local draft path: blog/do-not-use-mvcc-xmax-for-business-logic.md) | `xmax` 대신 실제 Batch 영향 행 수로 저장 결과를 계산한 이유 |

---

## 종합 글

개별 글이 충분히 쌓인 뒤 작성한다.

| ID | 우선순위 | 상태 | 제안 제목 | 작성 조건 |
|---|---|---|---|---|
| BLOG-079 | P1 | DRAFT | 나라장터 비동기 수집 시스템 설계 회고 (local draft path: blog/nara-async-collection-system-retrospective.md) | 개별 글 발행 후 본문 링크를 연결하는 종합 초안 |
| BLOG-080 | P2 | DRAFT | Mate를 만들며 다시 이해한 Backend 개발 (local draft path: blog/backend-learning-retrospective.md) | DB, Transaction, Test, 운영 실패 관련 학습 글을 묶은 회고 초안 |
| BLOG-081 | P2 | DRAFT | AI와 함께 개발하면서 검증 Workflow를 다시 설계한 과정 (local draft path: blog/ai-assisted-development-workflow-retrospective.md) | Workflow 장단점과 비용을 과장 없이 정리한 회고 초안 |

## 추천 발행 흐름

같은 분야만 연속으로 쓰지 않고 강한 설계 글, 짧은 트러블슈팅, 학습 글을 번갈아 작성한다.

1. `BLOG-001` Target Snapshot과 미도착 검출
2. `BLOG-053` Python `bool` 입력 검증 오류
3. `BLOG-002` DB Claim
4. `BLOG-009` Airflow zero-length mapping
5. `BLOG-003` Processing Token
6. `BLOG-065` Transaction과 DB Connection
7. `BLOG-007` Airflow Pool과 Priority
8. `BLOG-011` 테스트가 잘못된 정책을 고정한 경험
9. `BLOG-040` 과거 지역명을 그대로 저장한 이유
10. `BLOG-004` 원문 JSON과 Processing Job 분리

이후에는 그날의 목적에 따라 다음처럼 고른다.

- 포트폴리오용 설계 글: `P0` 또는 설계와 동시성 `P1`
- 짧은 문제 해결 글: 트러블슈팅 `P1/P2`
- 깊이 있는 학습 글: 학습 정리 `P1`
- AI 협업 회고: 테스트와 AI 개발 Workflow
- 전체 시스템 설명: 개별 글이 쌓인 뒤 종합 글

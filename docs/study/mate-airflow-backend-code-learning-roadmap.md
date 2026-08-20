# Mate Airflow → Backend 코드 완전 이해 로드맵

> Mate의 나라장터 수집 기능을 Airflow 진입점부터 Spring Backend, PostgreSQL 저장과 비동기 처리까지 실제 코드로 추적하는 장기 학습 문서다.

## 학습 현황

| 항목 | 현재 값 |
|---|---|
| 문서 생성일 | 2026-07-29 |
| 마지막 학습일 | 2026-07-29 |
| 전체 상태 | `IN_PROGRESS` |
| 현재 위치 | `L01-07 Airflow context, logical date, data interval` |
| 다음 학습 | `L01-07의 data interval과 현재 cron timetable 설정` |
| 완료한 소단원 | 3 |
| 진행 중인 소단원 | 1 |
| 복습·보완할 소단원 | 4 |
| 학습 기준 저장소 | `mate-pipelines`, `mate-backend`의 학습 시점 최신 코드 |

과거 대화에서 전체 흐름과 일부 개념을 미리 살펴봤지만, 실제 코드·문법·스키마까지 확인하지 않은 내용은 완료로 계산하지 않는다.

## 1. 최종 목표

최종 목표는 다음 흐름을 다른 사람에게 코드와 데이터베이스 수준으로 설명할 수 있는 상태가 되는 것이다.

```text
Airflow가 DAG를 로딩한다
→ Scheduler가 정해진 시간에 DagRun을 만든다
→ Task가 나라장터 API를 호출한다
→ 페이지 응답 묶음을 Backend에 HTTP로 전달한다
→ Backend가 요청을 검증한다
→ Collection Run, 원문 JSON, 공통 Job을 저장한다
→ commit 이후 비동기 Worker를 깨운다
→ Worker가 DB 처리권과 token을 얻는다
→ JSON item을 파싱하고 정규화한다
→ 공고·면허제한·지역·기초금액 테이블에 저장한다
→ 실패와 재시도 상태를 기록한다
→ Airflow가 readiness를 확인한다
→ operation과 Collection Run을 최종 완료한다
```

단순히 위 흐름을 암기하는 것이 아니다. 각 화살표마다 다음 질문에 답할 수 있어야 한다.

- 실제로 어느 파일과 함수가 실행되는가?
- Python 또는 Kotlin 문법은 정확히 무엇을 뜻하는가?
- 함수의 인자와 반환값은 무엇인가?
- 객체가 어느 계층의 어떤 타입으로 변환되는가?
- HTTP 요청과 응답 JSON의 스키마는 무엇인가?
- 어떤 테이블의 어떤 컬럼이 변경되는가?
- 트랜잭션은 어디서 시작하고 어디서 commit되는가?
- 중복, 실패, 재시도와 동시 실행에서는 무엇이 달라지는가?
- 테스트는 이 계약을 어떻게 증명하는가?

## 2. 학습 완료의 정의

소단원은 아래 조건을 모두 만족해야 `DONE`으로 표시한다.

- [ ] 실제 최신 코드 파일을 열어 진입점과 호출 대상을 확인했다.
- [ ] 주요 코드를 문장 단위가 아니라 줄 단위로 해석했다.
- [ ] 새로 나온 Python, Kotlin, Spring, Airflow, SQL 문법을 설명할 수 있다.
- [ ] 입력값, 중간 객체, 반환값을 실제 예시로 추적했다.
- [ ] 관련 HTTP 또는 DB 스키마를 확인했다.
- [ ] 정상 흐름과 대표적인 실패 흐름을 비교했다.
- [ ] 왜 현재 구조를 선택했는지 설명할 수 있다.
- [ ] 사용자가 자신의 말로 흐름을 다시 설명하거나 확인 문제에 답했다.
- [ ] 이해가 불완전한 질문을 이 문서의 `남은 질문`에 기록했다.

상태는 다음 네 가지만 사용한다.

| 상태 | 의미 |
|---|---|
| `TODO` | 아직 공식 학습하지 않음 |
| `IN_PROGRESS` | 현재 코드를 따라가며 학습 중 |
| `REVIEW` | 한 번 학습했지만 복습 또는 확인이 필요함 |
| `DONE` | 위 완료 조건을 모두 만족함 |

## 3. 한 번의 학습 진행 방식

한 번에 한 기능만 다룬다. 기능 안에서도 최소 단위 하나만 설명한다.

```text
1. 오늘 볼 코드의 한 줄 목적
2. 전체 흐름에서 현재 위치
3. 실제 파일과 진입 함수
4. 코드 줄 단위 해석
5. 새 문법 설명
6. 실행 시 객체와 값의 변화
7. HTTP 또는 DB 변화
8. 실패하거나 중복될 때의 차이
9. 왜 이렇게 설계했는지
10. 짧은 확인 문제
11. 진도 문서 갱신
```

설명 중 아직 배우지 않은 추상화를 먼저 사용하지 않는다. 예를 들어 `UseCase`, `Port`, `Adapter`라는 이름이 나오면 먼저 그 코드가 실제로 무슨 일을 하는지 본 뒤 아키텍처 이름을 붙인다.

## 4. 먼저 구분할 실행 단위

이 다섯 단위는 전체 학습에서 계속 사용한다.

| 단위 | 의미 | 대표 저장 위치 |
|---|---|---|
| 수집 실행 | 한 시간 범위를 처리하는 Airflow 실행 묶음 | `nara_collection_runs` |
| operation | 수집 실행 안의 공고·면허·지역 등 작업 종류 | `nara_collection_run_operations` |
| API 호출 | 나라장터에 보낸 페이지 또는 단건 요청 한 번 | Airflow Task 실행 |
| 원문 응답 묶음 | API 호출 한 번에서 받은 전체 JSON | 도메인별 source payload 한 행 |
| item | 원문 응답 배열 안의 개별 공고·제한·지역 데이터 | 정규화 결과 또는 failure 한 행 |

공통 Job은 원문 응답 묶음 하나를 처리하는 작업권이다.

```text
API 호출 1번
→ 원문 응답 묶음 1개
→ source payload 1행
→ processing Job 1행
→ 내부 item 0~N개
→ 도메인 결과 0~N행
```

## 5. 진도 대시보드

전체 과정은 23개 Part, 240개 소단원이다. 숫자를 빨리 채우는 것이 목표가 아니라, 완료 조건을 만족한 소단원만 하나씩 늘린다.

| Part | 주제 | 완료 | 전체 | 상태 |
|---:|---|---:|---:|---|
| 0 | 프로젝트 지도와 실행 환경 | 0 | 6 | `TODO` |
| 1 | Airflow 코드가 시작되는 지점 | 3 | 8 | `IN_PROGRESS` |
| 2 | Airflow 설정과 공용 실행 도구 | 0 | 7 | `TODO` |
| 3 | Collection Run 시작 기능 | 0 | 11 | `TODO` |
| 4 | 나라장터 조회 window와 pagination | 0 | 10 | `TODO` |
| 5 | 나라장터 API 호출 | 0 | 9 | `TODO` |
| 6 | Airflow에서 Backend로 원문 전달 | 0 | 9 | `TODO` |
| 7 | Backend HTTP 입구와 헥사고날 구조 | 0 | 11 | `TODO` |
| 8 | 원문과 공통 Job 접수 트랜잭션 | 0 | 11 | `TODO` |
| 9 | Commit 이후 비동기 실행 | 0 | 9 | `TODO` |
| 10 | Worker 처리권, token과 복구 | 0 | 12 | `TODO` |
| 11 | Handler 선택과 공통 처리 골격 | 0 | 10 | `TODO` |
| 12 | 공고 목록 원문 정규화 | 0 | 10 | `TODO` |
| 13 | 공고 식별, 최신성, 조건부 저장 | 0 | 15 | `TODO` |
| 14 | 면허제한 기능 | 0 | 9 | `TODO` |
| 15 | 참가가능지역 기능 | 0 | 8 | `TODO` |
| 16 | 기초금액과 A값 기능 | 0 | 12 | `TODO` |
| 17 | Readiness Sensor | 0 | 9 | `TODO` |
| 18 | Operation complete와 failure 전파 | 0 | 10 | `TODO` |
| 19 | PostgreSQL, Flyway, jOOQ와 JDBC | 0 | 15 | `TODO` |
| 20 | 테스트로 계약 증명하기 | 0 | 13 | `TODO` |
| 21 | 운영 관측과 디버깅 | 0 | 11 | `TODO` |
| 22 | 최종 종합 실습 | 0 | 15 | `TODO` |
| **전체** |  | **3** | **240** | `IN_PROGRESS` |

권장 학습 순서는 다음과 같다.

```text
1차: Part 0~13
     Airflow 시작부터 공고 저장까지 핵심 경로 완성

2차: Part 14~18
     면허·지역·기초금액 변형과 최종 완료 흐름 연결

3차: Part 19~21
     DB 내부, 테스트와 운영 디버깅으로 이해 심화

4차: Part 22
     도움 없이 전체 요청을 처음부터 끝까지 추적
```

매 학습 종료 시 반드시 다음 네 곳을 함께 갱신한다.

1. 문서 맨 위의 `학습 현황`
2. 이 `진도 대시보드`
3. 해당 소단원의 체크박스
4. `학습 기록`과 `현재 남은 질문`

## 6. 전체 학습 로드맵

### Part 0. 프로젝트 지도와 실행 환경

목표: 코드를 읽기 전에 두 저장소의 책임과 실행 환경을 구분한다.

- [ ] `L00-01` `mate-pipelines`, `mate-backend`, `mate-docs`의 책임
- [ ] `L00-02` 로컬 디렉터리, Git 저장소와 브랜치의 관계
- [ ] `L00-03` Airflow, Spring Boot, PostgreSQL 프로세스의 관계
- [ ] `L00-04` Docker Compose 컨테이너와 포트
- [ ] `L00-05` 환경변수, 비밀값, 설정 파일이 로딩되는 위치
- [ ] `L00-06` 전체 요청을 추적할 때 사용할 대표 샘플 값 정하기

대표 문서:

- `mate-docs/docs/00-project-map.md`
- `mate-pipelines/docker-compose.yaml`
- `mate-backend/mate-api/src/main/resources/application.yml`
- `mate-backend/mate-api/src/main/resources/config/application-db.yml`

### Part 1. Airflow 코드가 시작되는 지점

목표: Python 파일이 읽히는 순간부터 Task가 실행 대상이 되는 과정을 이해한다.

- [ ] `L01-01` DAG 파일 import와 DAG 객체 생성 — `REVIEW`: import는 학습했고 `with DAG(...)` 객체 생성·context manager를 보완한다.
- [x] `L01-02` Python module, import, 함수, decorator 문법 — `DONE`
- [ ] `L01-03` DAG ID, schedule, start date, catchup의 의미 — `REVIEW`: schedule과 catchup을 일부 학습했고 start date를 보완한다.
- [x] `L01-04` DAG parse 시점과 Task 실행 시점의 차이 — `DONE`
- [x] `L01-05` TaskFlow API와 `@task` decorator — `DONE`
- [ ] `L01-06` Task dependency와 `>>`, 함수 호출 표현 — `REVIEW`: XComArg 함수 호출 의존성은 학습했고 `>>`를 보완한다.
- [ ] `L01-07` Airflow context, logical date, data interval — `IN_PROGRESS`
- [ ] `L01-08` DagRun, TaskInstance와 retry 상태 — `REVIEW`: ORM 객체·DB 행·Operator 연결은 학습했고 상태 전이와 retry를 보완한다.

대표 코드:

- `mate-pipelines/dags/nara_bid_incremental_sync.py`
- `mate-pipelines/dags/nara_bid_backfill_sync.py`
- `mate-pipelines/dags/nara_bid_notice_enrichment_sync.py`

### Part 2. Airflow 설정과 공용 실행 도구

목표: DAG 코드 밖으로 분리된 설정, 로깅과 오류 처리 구조를 이해한다.

- [ ] `L02-01` `runtime_config.py`와 환경변수 파싱
- [ ] `L02-02` dataclass, type hint, optional과 기본값 문법
- [ ] `L02-03` Airflow Variable·Connection과 일반 환경변수의 차이
- [ ] `L02-04` 나라장터 API Pool과 동시 호출 제한
- [ ] `L02-05` 공통 Task 실행 wrapper
- [ ] `L02-06` 원격 HTTP 오류 분류와 retry 가능 여부
- [ ] `L02-07` 구조화 로그와 correlation 정보

대표 코드:

- `mate-pipelines/plugins/mate_pipelines/runtime_config.py`
- `mate-pipelines/plugins/mate_pipelines/task_execution.py`
- `mate-pipelines/plugins/mate_pipelines/remote_errors.py`
- `mate-pipelines/plugins/mate_pipelines/pipeline_logging.py`
- `mate-pipelines/plugins/mate_pipelines/nara/airflow_config.py`

### Part 3. Collection Run 시작 기능

목표: Airflow가 수집 실행을 Backend에 등록하는 하나의 수직 흐름을 완전히 추적한다.

- [ ] `L03-01` Airflow가 수집 window를 계산하는 코드
- [ ] `L03-02` `collectionRunKey`와 collection mode 생성
- [ ] `L03-03` Backend client가 HTTP 요청 body를 만드는 과정
- [ ] `L03-04` URL, method, header와 internal token
- [ ] `L03-05` Backend Controller의 route와 request DTO
- [ ] `L03-06` Jackson JSON 역직렬화와 Bean Validation
- [ ] `L03-07` Controller에서 UseCase를 호출하는 과정
- [ ] `L03-08` Command 객체와 Result 객체
- [ ] `L03-09` Collection Run과 operation 저장
- [ ] `L03-10` 트랜잭션 commit과 HTTP 응답
- [ ] `L03-11` 같은 `collectionRunKey`가 다시 들어온 경우의 멱등성

대표 코드:

- `mate-pipelines/plugins/mate_pipelines/backend/client.py`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/adapter/input/web/bid/NaraCollectionRunController.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/bid/collectionrun/NaraCollectionRunService.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/adapter/out/persistence/bid/NaraCollectionRunPersistenceAdapter.kt`
- `mate-backend/mate-api/src/main/resources/db/migration/V10__nara_collection_runs.sql`

### Part 4. 나라장터 조회 window와 pagination

목표: 어떤 시간 범위와 페이지를 왜 호출하는지, 요청 키가 어떻게 결정되는지 이해한다.

- [ ] `L04-01` incremental window 계산
- [ ] `L04-02` backfill window 계산
- [ ] `L04-03` 서울 시간대와 UTC 변환
- [ ] `L04-04` 나라장터 날짜 문자열 포맷
- [ ] `L04-05` 첫 페이지 요청과 `totalCount`
- [ ] `L04-06` 전체 페이지 수 계산
- [ ] `L04-07` Dynamic Task Mapping
- [ ] `L04-08` zero-length mapping
- [ ] `L04-09` XCom에 남기는 값과 남기지 않는 원문 JSON
- [ ] `L04-10` `requestKey` 생성과 중복 요청 식별

대표 코드:

- `mate-pipelines/plugins/mate_pipelines/nara/window.py`
- `mate-pipelines/plugins/mate_pipelines/nara/keys.py`
- `mate-pipelines/plugins/mate_pipelines/nara/payloads.py`
- `mate-docs/docs/lessons/airflow-zero-length-mapping-trigger-rule.md`

### Part 5. 나라장터 API 호출

목표: Task가 실제 HTTP 요청을 보내고 JSON 응답을 얻는 과정을 네트워크 수준까지 이해한다.

- [ ] `L05-01` 나라장터 client 객체 생성
- [ ] `L05-02` endpoint와 query parameter 조립
- [ ] `L05-03` `serviceKey`, `inqryDiv`, `pageNo`, `numOfRows`
- [ ] `L05-04` HTTP connection, timeout과 response
- [ ] `L05-05` status code와 나라장터 내부 `resultCode` 차이
- [ ] `L05-06` JSON decoding과 Python dict/list
- [ ] `L05-07` 등록일·변경일·공고번호 조회 구분
- [ ] `L05-08` retry 가능한 오류와 영구 오류
- [ ] `L05-09` Pool로 API 동시 호출을 제한하는 이유

대표 코드:

- `mate-pipelines/plugins/mate_pipelines/nara/client.py`
- `mate-pipelines/plugins/mate_pipelines/nara/payloads.py`

### Part 6. Airflow에서 Backend로 원문 전달

목표: 페이지 응답 묶음이 Backend 계약으로 포장되어 전송되는 과정을 이해한다.

- [ ] `L06-01` 원문 응답 묶음과 item의 차이
- [ ] `L06-02` payload envelope 생성
- [ ] `L06-03` `collectionRunId`, operation, request key 연결
- [ ] `L06-04` `requestParams`, `fetchedAt`, `payload` 스키마
- [ ] `L06-05` Python 객체의 JSON 직렬화
- [ ] `L06-06` Backend client의 POST 요청
- [ ] `L06-07` internal API 인증 header
- [ ] `L06-08` timeout, HTTP 실패와 Airflow Task retry
- [ ] `L06-09` Backend 응답의 `duplicate`와 Job ID 해석

대표 코드:

- `mate-pipelines/plugins/mate_pipelines/backend/client.py`
- `mate-pipelines/plugins/mate_pipelines/nara/payloads.py`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/global/security/InternalApiTokenFilter.kt`

### Part 7. Backend HTTP 입구와 헥사고날 구조

목표: HTTP 요청이 Controller, Application, Port, Adapter를 지나가는 이유를 실제 코드로 이해한다.

- [ ] `L07-01` Spring Boot 애플리케이션 시작과 component scan
- [ ] `L07-02` `@RestController`, `@RequestMapping`, `@PostMapping`
- [ ] `L07-03` Kotlin primary constructor와 의존성 주입
- [ ] `L07-04` request DTO, command, result의 차이
- [ ] `L07-05` input port와 UseCase interface
- [ ] `L07-06` application service 구현체
- [ ] `L07-07` output port와 persistence adapter
- [ ] `L07-08` domain enum과 entity
- [ ] `L07-09` mapper가 필요한 경계
- [ ] `L07-10` 예외가 `GlobalExceptionHandler`를 거쳐 응답되는 과정
- [ ] `L07-11` `CommonResponse` 응답 구조

대표 코드:

- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/MateApiApplication.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/global/common/CommonResponse.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/global/exception/GlobalExceptionHandler.kt`
- 공고 목록 `adapter/input`, `application/port`, `application/service`, `adapter/out` 패키지

### Part 8. 원문과 공통 Job 접수 트랜잭션

목표: 원문 JSON과 processing Job이 왜 분리되고 어떻게 함께 저장되는지 이해한다.

- [ ] `L08-01` 공통 Job과 도메인 source payload의 책임
- [ ] `L08-02` 요청값 검증 순서
- [ ] `L08-03` operation row lock
- [ ] `L08-04` `requestKey`로 기존 Job 조회
- [ ] `L08-05` 신규 요청과 중복 요청 분기
- [ ] `L08-06` Job `RECEIVED` 행 insert
- [ ] `L08-07` 도메인 원문 JSON 행 insert
- [ ] `L08-08` Job과 원문을 같은 트랜잭션에 저장하는 이유
- [ ] `L08-09` rollback 시 두 행이 함께 사라지는 원리
- [ ] `L08-10` `queryType + pageNo` 고유성
- [ ] `L08-11` PostgreSQL unique index와 partial index

대표 코드:

- `mate-backend/mate-api/src/main/resources/db/migration/V16__create_nara_source_payload_processing_jobs.sql`
- `mate-backend/mate-api/src/main/resources/db/migration/V18__contract_bid_notice_source_payload_common_job.sql`
- `mate-backend/mate-api/src/main/resources/db/migration/V26__bid_notice_query_type_and_freshness.sql`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/adapter/out/persistence/nara/NaraSourcePayloadProcessingJobPersistenceAdapter.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/adapter/out/persistence/bid/BidNoticeListSourcePayloadPersistenceAdapter.kt`

### Part 9. Commit 이후 비동기 실행

목표: HTTP 응답과 긴 정규화 작업을 분리하는 이벤트·대기열 구조를 이해한다.

- [ ] `L09-01` 왜 HTTP 요청 안에서 전체 JSON을 처리하지 않는가
- [ ] `L09-02` Spring transaction synchronization
- [ ] `L09-03` `AFTER_COMMIT` 이벤트
- [ ] `L09-04` event payload에 JSON 대신 Job ID만 넣는 이유
- [ ] `L09-05` event listener
- [ ] `L09-06` dispatcher와 executor queue
- [ ] `L09-07` `AsyncConfig`와 thread pool
- [ ] `L09-08` queue 제출 실패
- [ ] `L09-09` 서버 종료 시 메모리 queue와 DB Job의 차이

대표 코드:

- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/global/config/AsyncConfig.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/nara/sourcepayloadjob/NaraSourcePayloadJobDispatcher.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/bid/bidnoticelist/event/BidNoticeListSourcePayloadReceivedEventListener.kt`

### Part 10. Worker 처리권, token과 복구

목표: 여러 서버와 Worker가 같은 Job을 중복 처리하지 못하게 하는 DB 계약을 이해한다.

- [ ] `L10-01` coordinator와 claim service
- [ ] `L10-02` `RECEIVED → PROCESSING`
- [ ] `L10-03` 조건부 `UPDATE ... RETURNING`
- [ ] `L10-04` affected row가 0인 의미
- [ ] `L10-05` UUID processing token
- [ ] `L10-06` attempt count와 processing started time
- [ ] `L10-07` 동시에 두 Worker가 claim할 때 PostgreSQL 동작
- [ ] `L10-08` 오래된 Worker의 결과 저장 차단
- [ ] `L10-09` retry 가능한 실패와 영구 실패
- [ ] `L10-10` `RETRY_WAIT`와 next retry time
- [ ] `L10-11` recovery scheduler
- [ ] `L10-12` exhausted failure와 terminal failure handler

대표 코드:

- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/nara/sourcepayloadjob/NaraSourcePayloadJobCoordinator.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/nara/sourcepayloadjob/NaraSourcePayloadJobClaimService.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/nara/sourcepayloadjob/NaraSourcePayloadJobRecoveryService.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/adapter/input/scheduler/nara/NaraSourcePayloadJobRecoveryScheduler.kt`
- `mate-docs/docs/study/backend/database-work-claim-and-recovery.md`

### Part 11. Handler 선택과 공통 처리 골격

목표: payload 종류가 달라도 동일하게 재사용되는 처리 흐름을 이해한다.

- [ ] `L11-01` `payloadType` enum
- [ ] `L11-02` Handler interface
- [ ] `L11-03` Handler registry와 Spring collection injection
- [ ] `L11-04` Job policy와 policy registry
- [ ] `L11-05` preparation과 finalizer 분리
- [ ] `L11-06` 긴 JSON 파싱을 transaction 밖에서 수행하는 이유
- [ ] `L11-07` prepared result
- [ ] `L11-08` finalizer의 짧은 transaction
- [ ] `L11-09` 성공, 부분 성공, 전체 실패 상태 계산
- [ ] `L11-10` count invariant

대표 코드:

- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/nara/sourcepayloadjob/NaraSourcePayloadJobHandler.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/nara/sourcepayloadjob/NaraSourcePayloadJobHandlerRegistry.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/nara/sourcepayloadjob/NaraSourcePayloadJobPolicy.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/nara/sourcepayloadjob/NaraSourcePayloadJobPreparedResult.kt`

### Part 12. 공고 목록 원문 정규화

목표: 페이지 JSON의 개별 공고가 `bid_notices` 행으로 바뀌는 과정을 완전히 추적한다.

- [ ] `L12-01` 공고 목록 Handler 진입
- [ ] `L12-02` source payload 조회
- [ ] `L12-03` Jackson tree와 JSON parser
- [ ] `L12-04` item 배열 순회
- [ ] `L12-05` 필수 필드와 nullable 필드
- [ ] `L12-06` 문자열·숫자·날짜 변환
- [ ] `L12-07` item별 parse success와 failure
- [ ] `L12-08` parsed item에서 upsert command로 변환
- [ ] `L12-09` 원문 item 수와 DB 저장 대상 수의 차이
- [ ] `L12-10` failure row와 raw item JSON

대표 코드:

- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/bid/bidnoticelist/job/BidNoticeListSourcePayloadJobHandler.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/bid/bidnoticelist/job/BidNoticeListSourcePayloadPreparationService.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/bid/bidnoticelist/parser/NaraBidNoticeListPayloadParser.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/bid/NaraBidNoticeUpsertCommandMapper.kt`

### Part 13. 공고 식별, 최신성, 조건부 저장

목표: MAT-50에서 확정한 공고 버전 보호와 batch 저장을 SQL·동시성 수준까지 이해한다.

- [ ] `L13-01` `bidNtceNo + bidNtceOrd` 공고 식별키
- [ ] `L13-02` 공고차수와 수정 버전의 차이
- [ ] `L13-03` `chgDt`, `rgstDt`, `fetchedAt`의 차이
- [ ] `L13-04` `sourceVersionAt` 파싱
- [ ] `L13-05` 같은 batch 안에서 key별 최신 버전 선택
- [ ] `L13-06` 같은 key·같은 버전·같은 내용의 중복
- [ ] `L13-07` 같은 key·같은 버전·다른 내용의 영구 실패
- [ ] `L13-08` 저장 대상 정렬과 lock 순서
- [ ] `L13-09` `INSERT ... ON CONFLICT DO NOTHING`
- [ ] `L13-10` 충돌 대상의 조건부 `UPDATE`
- [ ] `L13-11` `deleted_at IS NULL` 정책
- [ ] `L13-12` JDBC batch와 affected row 배열
- [ ] `L13-13` inserted, updated, unchanged 계산
- [ ] `L13-14` 동시 Worker 처리에서도 최신 데이터가 남는 이유
- [ ] `L13-15` Collection Run 공고 연결과 삭제 공고 처리

대표 코드:

- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/bid/NaraBidNoticeSourceVersionResult.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/bid/bidnoticelist/job/BidNoticeListSourcePayloadPreparationService.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/bid/bidnoticelist/job/BidNoticeListSourcePayloadJobFinalizer.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/adapter/out/persistence/bid/BidNoticePersistenceAdapter.kt`
- `mate-backend/mate-api/src/main/resources/db/migration/V26__bid_notice_query_type_and_freshness.sql`

### Part 14. 면허제한 기능

목표: 공고 목록과 같은 공통 Job 골격이 면허제한 도메인에서 어떻게 달라지는지 이해한다.

- [ ] `L14-01` 면허제한 window 수집 Task
- [ ] `L14-02` 대상 공고 범위
- [ ] `L14-03` 면허제한 source payload 접수
- [ ] `L14-04` parser와 업종 후보
- [ ] `L14-05` OR group, AND requirement, allowed industry
- [ ] `L14-06` 공고·업종 master 연결
- [ ] `L14-07` 정상 결과와 failure
- [ ] `L14-08` `HAS_ROWS`, `NO_ROWS`, `FETCH_FAILED`
- [ ] `L14-09` 재수집과 repair 흐름

대표 코드:

- `mate-pipelines/dags/nara_bid_notice_license_limit_sync.py`
- `mate-pipelines/plugins/mate_pipelines/nara/license_limit_payloads.py`
- Backend의 `application/service/bid/licenselimit` 패키지
- `mate-backend/mate-api/src/main/resources/db/migration/V8__bid_notice_license_limits.sql`

### Part 15. 참가가능지역 기능

목표: 원문 지역명이 지역 master와 이력 데이터에 매칭되는 과정을 이해한다.

- [ ] `L15-01` 참가가능지역 수집 Task와 payload
- [ ] `L15-02` request scope
- [ ] `L15-03` parser와 원문 지역명
- [ ] `L15-04` region master와 행정구역 이력
- [ ] `L15-05` exact match와 과거 명칭 match
- [ ] `L15-06` `MATCHED`, `NEEDS_REVIEW` 등 매칭 상태
- [ ] `L15-07` 현재 Run 공고만 연결하는 범위
- [ ] `L15-08` 결과와 failure 저장

대표 코드:

- `mate-pipelines/plugins/mate_pipelines/nara/participation_region_payloads.py`
- Backend의 `application/service/bid/participationregion` 패키지
- `mate-backend/mate-api/src/main/resources/db/migration/V12__participation_region_model.sql`
- `mate-docs/docs/domain/participation-region.md`

### Part 16. 기초금액과 A값 기능

목표: 늦게 공개되는 데이터와 단건 재확인이라는 별도 도메인 규칙을 이해한다.

- [ ] `L16-01` 기초금액과 A값의 도메인 의미
- [ ] `L16-02` WINDOW와 BID_NOTICE request scope
- [ ] `L16-03` 공고와 별도 시점에 공개되는 이유
- [ ] `L16-04` 현재 Run이 아닌 전체 활성 공고 연결
- [ ] `L16-05` 기초금액 source payload parser
- [ ] `L16-06` base amount upsert
- [ ] `L16-07` A값과 구성 항목
- [ ] `L16-08` 공개·획득·계산·검토 상태 분리
- [ ] `L16-09` 재확인 대상 선정 policy
- [ ] `L16-10` 자동·수동 collection request
- [ ] `L16-11` 기술적 실패와 영구 실패
- [ ] `L16-12` 구성 항목 검토와 재처리

대표 코드:

- Backend의 `application/service/bid/baseamount` 패키지
- `mate-backend/mate-api/src/main/resources/db/migration/V21__base_amount_schema.sql`
- `mate-backend/mate-api/src/main/resources/db/migration/V27__base_amount_collection_recovery.sql`
- `mate-backend/mate-api/src/main/resources/db/migration/V28__base_amount_manual_collection_requests.sql`
- `mate-docs/docs/architecture/base-amount-processing.md`

### Part 17. Readiness Sensor

목표: Airflow가 Backend의 비동기 처리 완료를 어떻게 안전하게 기다리는지 이해한다.

- [ ] `L17-01` 원문 접수 성공과 정규화 완료의 차이
- [ ] `L17-02` readiness API 요청
- [ ] `L17-03` Job 상태별 집계 SQL
- [ ] `L17-04` pending, processed, partial, failed count
- [ ] `L17-05` `readyToComplete`의 정확한 의미
- [ ] `L17-06` Sensor poke와 reschedule
- [ ] `L17-07` timeout과 poke interval
- [ ] `L17-08` terminal Job이지만 전체 실패인 경우
- [ ] `L17-09` 정상 0건과 Job 0건

대표 코드:

- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/port/input/bid/collectionrun/NaraCollectionRunOperationReadinessQuery.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/bid/collectionrun/NaraCollectionRunService.kt`
- `mate-pipelines/dags/nara_bid_notice_enrichment_sync.py`

### Part 18. Operation complete와 failure 전파

목표: 모든 페이지가 끝난 뒤 operation과 Collection Run 상태가 확정되는 과정을 이해한다.

- [ ] `L18-01` operation complete 요청
- [ ] `L18-02` complete 직전 readiness 재검증
- [ ] `L18-03` total, fetched, payload count
- [ ] `L18-04` row가 없는 대상의 `NO_ROWS` 확정
- [ ] `L18-05` `COMPLETED`, `PARTIALLY_FAILED`, `FAILED`
- [ ] `L18-06` operation failure 요청
- [ ] `L18-07` 후속 operation의 `SKIPPED`, `ABORTED`
- [ ] `L18-08` 전체 Collection Run 상태 재계산
- [ ] `L18-09` Airflow trigger rule과 failure callback
- [ ] `L18-10` 현재 `PENDING/RUNNING` 상태 모델의 리팩토링 지점

대표 코드:

- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/bid/collectionrun/NaraCollectionRunService.kt`
- `mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/domain/bid/service/NaraCollectionRunOperationSequence.kt`
- `mate-backend/mate-api/src/main/resources/db/migration/V23__collection_run_operation_failure.sql`

### Part 19. PostgreSQL, Flyway, jOOQ와 JDBC

목표: 애플리케이션 코드 아래에서 SQL이 실행되는 과정을 이해한다.

- [ ] `L19-01` PostgreSQL table, row, column, constraint
- [ ] `L19-02` PK, FK, unique index와 partial index
- [ ] `L19-03` `NULL`과 세 값 논리
- [ ] `L19-04` Flyway migration 순서
- [ ] `L19-05` migration과 기존 데이터 backfill
- [ ] `L19-06` jOOQ code generation
- [ ] `L19-07` generated table/record/field
- [ ] `L19-08` DSL query가 SQL로 변환되는 과정
- [ ] `L19-09` JDBC Driver, PreparedStatement와 bind parameter
- [ ] `L19-10` connection pool
- [ ] `L19-11` transaction, commit, rollback
- [ ] `L19-12` MVCC와 row lock
- [ ] `L19-13` isolation level
- [ ] `L19-14` batch execution
- [ ] `L19-15` 실행 계획과 index 확인

대표 문서:

- `mate-docs/docs/architecture/backend-jooq.md`
- `mate-docs/docs/study/backend/jooq-and-jdbc-driver.md`
- Backend의 `src/main/resources/db/migration`

### Part 20. 테스트로 계약 증명하기

목표: 구현 설명을 믿지 않고 테스트 코드와 실행 결과로 계약을 검증한다.

- [ ] `L20-01` Python pytest 기본 문법
- [ ] `L20-02` Airflow DagBag과 DAG 구조 테스트
- [ ] `L20-03` mock, fake와 monkeypatch
- [ ] `L20-04` Kotlin JUnit 5 문법
- [ ] `L20-05` AssertJ assertion
- [ ] `L20-06` 단위 테스트와 Spring 통합 테스트
- [ ] `L20-07` Testcontainers가 PostgreSQL을 띄우는 과정
- [ ] `L20-08` Flyway migration 검증
- [ ] `L20-09` transaction rollback 테스트
- [ ] `L20-10` 멱등 요청 테스트
- [ ] `L20-11` 동시성 테스트와 latch/future
- [ ] `L20-12` PostgreSQL backend PID와 lock 대기 확인
- [ ] `L20-13` 전체 테스트와 JaCoCo gate

대표 코드:

- `mate-pipelines/tests`
- `mate-backend/mate-api/src/test`
- `mate-docs/docs/study/backend/testcontainers.md`

### Part 21. 운영 관측과 디버깅

목표: 문제가 발생했을 때 Airflow, Backend와 DB 중 어디를 확인할지 판단한다.

- [ ] `L21-01` 하나의 collection run을 끝까지 추적하는 식별자
- [ ] `L21-02` Airflow DAG·Task 로그
- [ ] `L21-03` Backend 구조화 로그와 MDC
- [ ] `L21-04` HTTP request/response 오류
- [ ] `L21-05` processing Job 상태 조회
- [ ] `L21-06` source payload 원문 확인
- [ ] `L21-07` item failure 확인
- [ ] `L21-08` retry/recovery 상태 확인
- [ ] `L21-09` PostgreSQL lock과 blocking session
- [ ] `L21-10` operation과 Run 집계 불일치 진단
- [ ] `L21-11` 관리자 화면에서 보여줘야 할 운영 정보

대표 문서:

- `mate-docs/docs/study/backend/structured-logging-mdc.md`
- `mate-docs/docs/architecture/nara-source-payload-processing-jobs.md`
- `mate-admin/docs/collection-run-admin-api.md`

### Part 22. 최종 종합 실습

목표: 샘플 데이터 하나를 실제 코드, HTTP와 DB를 통해 처음부터 끝까지 독립적으로 추적한다.

- [ ] `L22-01` 샘플 collection window 정하기
- [ ] `L22-02` DAG parse와 Task graph 설명
- [ ] `L22-03` 나라장터 요청 URL과 파라미터 계산
- [ ] `L22-04` Backend 요청 JSON 직접 작성
- [ ] `L22-05` Controller부터 persistence까지 호출 경로 그리기
- [ ] `L22-06` 생성될 DB 행 예측
- [ ] `L22-07` Worker claim과 token 변화 예측
- [ ] `L22-08` 공고 item 정규화 결과 예측
- [ ] `L22-09` readiness 응답 예측
- [ ] `L22-10` operation과 Run 최종 상태 예측
- [ ] `L22-11` 중복 요청 시나리오
- [ ] `L22-12` 부분 실패 시나리오
- [ ] `L22-13` Worker 중단과 recovery 시나리오
- [ ] `L22-14` 오래된 공고가 늦게 도착하는 동시성 시나리오
- [ ] `L22-15` 전체 구조를 코드 링크와 함께 직접 설명

## 7. 문법 학습 목록

문법은 별도 이론 강의로 한꺼번에 외우지 않는다. 실제 기능 코드에서 처음 등장할 때 아래 목록을 함께 갱신한다.

### Python

- [ ] module과 import
- [ ] 함수 정의, 인자, 반환값
- [ ] type hint
- [ ] list, dict, tuple과 comprehension
- [ ] dataclass
- [ ] decorator
- [ ] context manager
- [ ] exception과 `try/except/finally`
- [ ] datetime과 timezone
- [ ] generator와 iterator
- [ ] closure
- [ ] mock과 monkeypatch

### Airflow

- [ ] DAG
- [ ] TaskFlow API
- [ ] Operator와 Sensor
- [ ] Task dependency
- [ ] Dynamic Task Mapping
- [ ] XCom
- [ ] Pool
- [ ] retry와 trigger rule
- [ ] logical date와 data interval
- [ ] parse time과 run time

### Kotlin

- [ ] `val`, `var`와 타입 추론
- [ ] class와 primary constructor
- [ ] data class
- [ ] interface와 구현
- [ ] nullable type과 safe call
- [ ] Elvis operator
- [ ] `when`
- [ ] collection 함수
- [ ] lambda
- [ ] extension function
- [ ] generic
- [ ] sealed class/interface
- [ ] enum
- [ ] scope function
- [ ] exception
- [ ] coroutine 또는 Java executor 경계

### Spring

- [ ] component scan과 bean
- [ ] constructor injection
- [ ] Controller annotation
- [ ] request mapping
- [ ] validation
- [ ] transaction proxy
- [ ] application event
- [ ] async executor
- [ ] scheduler
- [ ] security filter chain
- [ ] exception handler
- [ ] configuration properties

### SQL, PostgreSQL와 jOOQ

- [ ] DDL과 DML
- [ ] PK, FK, unique와 check
- [ ] index와 partial index
- [ ] join
- [ ] `INSERT`
- [ ] `ON CONFLICT`
- [ ] 조건부 `UPDATE`
- [ ] `RETURNING`
- [ ] transaction
- [ ] MVCC와 lock
- [ ] batch
- [ ] jOOQ DSL
- [ ] JDBC affected row

### HTTP와 JSON

- [ ] URL, path, query parameter
- [ ] method
- [ ] header
- [ ] status code
- [ ] request/response body
- [ ] JSON object와 array
- [ ] serialization/deserialization
- [ ] timeout
- [ ] idempotency
- [ ] authentication과 authorization

## 8. 현재 개념 예습 상태

다음 내용은 과거 대화에서 개념적으로 살펴봤다. 공식 코드 학습을 완료했다는 뜻은 아니다.

- Collection Run과 operation의 역할
- 원문 응답 묶음과 개별 item의 차이
- source payload와 공통 processing Job의 분리
- 원문과 Job을 같은 트랜잭션에 저장하는 이유
- commit 이후 Job ID를 메모리 queue에 제출하는 흐름
- Worker claim과 processing token의 목적
- readiness와 operation complete의 차이
- 공고번호·공고차수와 원본 버전 시각의 차이
- `INSERT ... ON CONFLICT DO NOTHING` 후 조건부 `UPDATE`
- inserted, updated, unchanged 건수의 차이

공식 학습에서는 위 개념도 실제 파일과 문법부터 다시 확인한다.

## 9. 학습 기록

매 학습이 끝나면 새 행을 추가한다.

| 날짜 | 소단원 | 종료 상태 | 이해한 핵심 | 남은 질문 | 다음 학습 |
|---|---|---|---|---|---|
| 2026-07-29 | `L00-00` | `DONE` | 전체 학습 범위와 진도 관리 기준 작성 | 없음 | `L01-01` |
| 2026-07-29 | `L01-02`, `L01-04`, `L01-05` | `DONE` | Python import·함수·decorator·bound method·`__call__`, parse와 run 시점, `_TaskDecorator`에서 Operator와 XComArg가 만들어지는 과정 | 없음 | `L01-07` |
| 2026-07-29 | `L01-01`, `L01-03`, `L01-06`, `L01-08` | `REVIEW` | Dag Processor와 Scheduler 역할, XComArg 의존성, DagRun·TaskInstance ORM과 Operator 실행 연결 | `with DAG(...)`, start date, `>>`, retry 상태 전이 보완 필요 | `L01-07` |

## 10. 현재 남은 질문

학습 중 생긴 질문을 해결 전까지 지우지 않는다. 해결되면 답과 관련 소단원을 기록한다.

| ID | 질문 | 발생 소단원 | 상태 | 답 또는 연결 문서 |
|---|---|---|---|---|
| Q-001 | 증분 수집 overlap을 기본으로 두기로 결정했는가? | `L04-01` 예습 | `RESOLVED` | 코드·runbook 기본값은 0이며, 도메인 문서는 전체 누락을 retry/backfill/manual repair로 복구한다. 작은 overlap 운영값은 아직 확정되지 않았다. |
| Q-002 | 실패하거나 생성되지 않은 30분 window를 자동 감지하고 backfill하는가? | `L04-01` 예습 | `OPEN` | 현재 문서에는 Airflow 책임으로 적혀 있지만 현 DAG에서 자동 감지·복구 연결은 확인되지 않았다. |

## 11. 자주 헷갈린 개념 기록

| 개념 A | 개념 B | 구분 |
|---|---|---|
| DAG parse | Task 실행 | Python 파일을 읽어 작업 그래프를 만드는 시점과 실제 업무 코드를 실행하는 시점 |
| 수집 실행 | API 호출 | 시간 범위 전체 작업 묶음과 페이지 요청 한 번 |
| 원문 응답 묶음 | item | 페이지 전체 JSON과 배열 내부의 공고 한 건 |
| source payload | processing Job | 받은 원문 증거와 그 원문을 처리하는 실행 장부 |
| Job `RECEIVED` | 도메인 저장 완료 | 원문과 Job의 안전한 접수와 정규화 결과 저장 완료 |
| 공고차수 | 공고 수정 버전 | 재공고·재입찰 차수와 같은 차수 내부의 최신 내용 |
| `fetchedAt` | `sourceVersionAt` | Mate가 응답을 받은 시각과 나라장터 원본 내용의 버전 시각 |
| readiness | operation complete | 완료 가능한지 읽는 조회와 실제 상태를 바꾸는 명령 |
| 메모리 queue | DB Job | 빠르게 Worker를 깨우는 장치와 유실되지 않는 처리 장부 |
| `HttpOnly` | JWT | 브라우저 저장·전송 방식과 토큰 형식 |

## 12. 다음 학습 세션

다음에는 진행 중인 `L01-07 Airflow context, logical date, data interval`을 마무리한다.

범위:

```text
1. get_current_context()가 실행 시점에 제공되는 과정 — 학습 완료
2. context["params"] 값의 출처 — 학습 완료
3. logical_date와 실제 Task 시작 시각의 차이 — 학습 완료
4. data_interval_start와 data_interval_end
5. Airflow 3.2.1 cron timetable 설정에 따른 logical date 차이
6. 우리 window 계산이 어떤 설정을 전제로 하는지
```

`L01-07`을 마치면 `L01-08`의 TaskInstance 상태 전이와 retry를 보완하고, Part 1의 `REVIEW` 항목을 차례로 마무리한다.

## 13. 관련 문서

- [프로젝트 전체 지도](../00-project-map.md)
- [Airflow 데이터 파이프라인](../architecture/data-pipeline-airflow.md)
- [나라장터 원본 처리 Job 아키텍처](../architecture/nara-source-payload-processing-jobs.md)
- [Source Payload 정책](../architecture/source-payload-policy.md)
- [기초금액 비동기 처리](../architecture/base-amount-processing.md)
- [DB 기반 작업 선점과 복구](backend/database-work-claim-and-recovery.md)
- [jOOQ와 JDBC Driver](backend/jooq-and-jdbc-driver.md)
- [Testcontainers 작동 원리](backend/testcontainers.md)

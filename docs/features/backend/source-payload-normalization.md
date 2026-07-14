# Source Payload Normalization

## 1. 기능 목적

Airflow가 수집한 나라장터 원본 JSON을 backend가 안전하게 보존하고, 사용자 조회·필터·추천에 사용할 도메인 데이터로 비동기 정규화한다.

이 기능은 다음을 함께 만족해야 한다.

- 외부 원본 보존
- 같은 요청의 중복 저장 방지
- 정상 item 최대 반영
- 실패 item 추적
- 서버 장애 후 재시도
- 여러 서버의 중복 처리 방지
- Airflow의 명확한 완료 판단

## 2. 전체 흐름

```mermaid
sequenceDiagram
    participant A as Airflow
    participant N as 나라장터
    participant B as Backend
    participant D as PostgreSQL

    A->>N: window/page API 호출
    N-->>A: 원본 JSON
    A->>B: 원본 ingest 요청
    B->>D: processing Job + 도메인 원본 저장
    B-->>A: 접수 결과
    B->>D: Job claim
    B->>B: JSON 파싱과 도메인 계산
    B->>D: 결과 + 실패 item + Job 상태 원자 저장
    A->>B: readiness 확인
    B-->>A: pending/processed/failed count
    A->>B: operation complete
```

Airflow가 정규화 process API를 직접 호출하지 않는다. backend가 원본 저장 commit 이후 비동기 처리를 시작하고, Airflow는 readiness API로 종료 여부를 확인한다.

## 3. 데이터 구조

처리 상태와 원본 JSON을 분리한다.

```text
nara_source_payload_processing_jobs
-> 선점, 상태, 재시도, count

도메인 source payload table
-> 요청 조건과 원본 JSON

도메인 result/failure table
-> 서비스 데이터와 item 오류
```

도메인 원본 테이블을 유지하므로 참가가능지역, 업종, 기초금액이 서로 다른 제약조건과 보존 정책을 가질 수 있다. 공통 Job을 사용하므로 선점·재시도·복구와 readiness 의미는 같게 유지한다.

## 4. 처리 상태

| 상태 | 의미 |
|---|---|
| RECEIVED | Job과 원본 저장 완료 |
| PROCESSING | 한 worker가 처리권을 가지고 처리 중 |
| RETRY_WAIT | 일시적 오류 후 재시도 대기 |
| PROCESSED | 모든 item 정상 반영 |
| PARTIALLY_PROCESSED | 정상 item 반영, 오류 item 별도 기록 |
| FAILED | 정상 반영 0건 또는 최대 재시도 소진 |

지역의 `UNMATCHED`처럼 도메인 매칭 결과는 처리 Job 실패와 다르다. 원문 지역명을 정상적으로 읽고 `UNMATCHED`로 저장했다면 Job 관점에서는 정상 처리다.

## 5. 부분 실패

원본 100건 중 99건이 정상이고 1건만 필수값이 없다면 다음처럼 처리한다.

```text
정상 99건 -> 도메인 결과 저장
오류 1건 -> failure table에 raw item과 오류 저장
Job -> PARTIALLY_PROCESSED
```

WINDOW 응답에 이번 collection run 밖의 item이 포함되면 실패가 아니라 `excluded_item_count`로 집계한다. item 분류가 끝난 terminal 처리 결과는 `성공 + 실패 + 제외 = 원문 item 수`로 설명할 수 있다.

DB 일시 장애처럼 재실행하면 성공할 가능성이 있는 오류는 `RETRY_WAIT`로 이동한다. 같은 원본을 다시 읽어도 고쳐지지 않는 데이터 오류는 반복 재시도하지 않는다.

## 6. 동시성과 장애 복구

여러 서버가 같은 Job을 제출받아도 조건부 `UPDATE ... RETURNING`에서 한 worker만 처리권을 얻는다.

`processing_token`은 timeout 뒤 새 worker가 Job을 가져간 경우 오래된 worker가 결과를 뒤늦게 덮어쓰지 못하게 한다.

처리 중 서버가 종료되면 recovery scheduler가 오래된 `PROCESSING`, 실행되지 않은 `RECEIVED`, 재시도 시각이 지난 `RETRY_WAIT` Job을 다시 제출한다.

## 7. 트랜잭션 경계

```text
짧은 트랜잭션 1: Job + 원본 저장
트랜잭션 밖: JSON 파싱과 계산
짧은 트랜잭션 2: token 검증 + 결과/failure + 최종 상태
```

긴 JSON 처리 동안 DB connection과 row lock을 붙잡지 않는다. 결과와 Job 최종 상태는 같은 트랜잭션에서 확정한다.

## 8. 테스트 전략

- 같은 request key의 동시 접수가 Job과 원본을 한 건만 만드는지
- 같은 Job 동시 claim에서 한 worker만 성공하는지
- stale worker의 이전 token으로 결과를 저장할 수 없는지
- 정상과 오류 item이 섞였을 때 부분 성공하는지
- 결과 저장 실패 시 Job 완료도 rollback되는지
- 서버 종료 뒤 stale Job이 복구되는지
- queue가 가득 차도 원본과 Job이 유실되지 않는지
- Airflow readiness가 pending, partial, failed를 구분하는지

## 9. 운영에서 볼 값

- payload type별 `RECEIVED`, `PROCESSING`, `RETRY_WAIT` 적체량
- 처리 지연 시간
- 평균 시도 횟수와 최대 시도 소진 수
- `PARTIALLY_PROCESSED` 비율
- stale recovery 수
- queue rejection 수
- 원본 없는 orphan Job 수

## 10. 관련 문서

- [나라장터 원본 처리 Job 아키텍처](../../architecture/nara-source-payload-processing-jobs.md)
- [Source Payload 정책](../../architecture/source-payload-policy.md)
- [Source Payload 부분 성공 결정](../../decisions/ADR-0003-source-payload-partial-success.md)
- [DB 기반 작업 선점과 복구](../../study/backend/database-work-claim-and-recovery.md)

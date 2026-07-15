# Source Payload 정책

## 이 문서를 읽는 법

이 문서는 나라장터 원본 응답을 Mate가 어떻게 저장하고, 처리 상태를 어떻게 표현하는지 정리한 표준 계약이다.

여기서 말하는 `Source Payload`는 "나라장터 API 응답 원본 JSON"이다. 공고 목록, 면허제한, 참가가능지역, 기초금액처럼 API 종류는 달라도 기본 원칙은 같다.

```text
Airflow가 나라장터 API 호출
-> backend에 원본 JSON 저장 요청
-> backend가 공통 Job과 원본을 함께 보존
-> HTTP 접수 응답
-> backend worker가 도메인 테이블로 비동기 정규화
-> 공통 Job 상태와 실패 item을 기록
```

처리 Job 상태명은 모든 source payload 계열에서 같은 의미로 사용한다. 같은 개념에 여러 이름을 쓰지 않기 위해 부분 성공 상태의 표준 용어는 `PARTIALLY_PROCESSED`로 통일한다.

## 기본 구조

나라장터 API 응답은 페이지 단위로 원본 JSON을 저장한다.

예:

- 나라장터 목록 API 1페이지
- 공고 100건 포함
- `bid_notice_source_payloads` 1행
- `payload_json`에 원본 전체 보존

backend는 공통 처리 Job과 도메인별 원본을 하나의 트랜잭션에서 저장한다. commit 이후 backend 비동기 worker가 원본을 파싱해 `bid_notices` 등 도메인 테이블로 정규화한다.

Airflow는 정규화 process API를 직접 호출하지 않는다. readiness API로 backend 처리 상태를 확인한 뒤 operation complete를 호출한다.

원본 JSON은 API 종류별 테이블에 보존하고, 선점·재시도·복구 상태는 공통 processing Job에서 관리한다. 상세 구조는 [나라장터 원본 처리 Job 아키텍처](nara-source-payload-processing-jobs.md)를 따른다.

원본 테이블은 요청 정보와 응답 JSON을 보존하는 증거다. 처리 상태, token, 시도 횟수, 재시도 시각과 성공·실패·제외 건수는 공통 Job만 소유한다.

## 상태

- `RECEIVED`: Job과 원본 저장 완료
- `PROCESSING`: 정규화 처리 중
- `RETRY_WAIT`: 일시적 시스템 오류로 재시도 대기
- `PROCESSED`: 실패 item 없이 모든 item을 정상 반영하거나 의도적으로 제외한 상태. 정상 0건 응답도 포함
- `PARTIALLY_PROCESSED`: 일부 item은 반영 실패했지만 정상 item은 반영
- `FAILED`: item 또는 페이지 오류로 정상 반영 item이 없거나, 제한된 시스템 오류 재시도를 모두 소진한 상태

`PROCESSED_WITH_ERRORS`는 예전 일반 공고 source payload에서 쓰던 이름이다. 새 구현과 문서에서는 같은 의미를 `PARTIALLY_PROCESSED`로 표현한다.

## 부분 실패 정책

개별 공고 데이터 오류와 시스템 오류를 구분한다.

- 필수 원본키 누락, 형식 오류: 해당 item만 실패 처리
- 정상 item: 저장
- 일부 실패가 있으면 Job 상태는 `PARTIALLY_PROCESSED`
- DB 연결 실패, lock timeout 등 일시적 오류: transaction rollback 후 제한된 횟수만 재시도
- 최대 재시도 소진 또는 오류가 발생한 페이지에서 정상 반영 item 0건: `FAILED`

예를 들어 한 페이지에 100건이 있고 99건은 정상, 1건만 필수키가 없다면 정상 99건은 저장한다. 실패한 1건은 실패 item으로 기록하고 Job 상태를 `PARTIALLY_PROCESSED`로 둔다.

WINDOW 응답에는 이번 collection run 범위 밖 item이 포함될 수 있다. 범위 밖 item은 성공이나 실패가 아니라 `excluded_item_count`로 기록한다. item 분류가 끝난 terminal 처리 결과는 `성공 + 실패 + 제외 = 원문 item 수`를 만족해야 한다.

반대로 JSON envelope 자체가 깨졌거나 DB 오류 때문에 transaction을 보장할 수 없으면 정상 item을 따로 살리지 않고 `FAILED`로 둔다.

나라장터의 정상 데이터 없음 응답인 `resultCode=03`은 실패가 아니다. 원본 JSON을 보존하고 `item_count=0`, `succeeded_item_count=0`, `failed_item_count=0`인 `PROCESSED` Job으로 완료한다.

## 실패 item 저장

개별 실패는 별도 테이블에 저장한다.

저장 후보:

- source payload id
- item index
- 원본 공고키 후보
- error code
- error message
- raw item JSON
- resolution status

이렇게 해야 운영자가 어떤 공고가 누락됐는지 추적하고, 나중에 재처리할 수 있다.

## Airflow와 backend의 책임

Airflow는 "언제, 어떤 나라장터 API를, 어떤 범위로 호출할지"를 책임진다.

backend는 "받은 원본 JSON을 어떻게 Mate 도메인으로 해석하고 저장할지"를 책임진다.

| 책임 | Airflow | Backend |
|---|---|---|
| 나라장터 API 호출 | 담당 | 하지 않음 |
| source payload 원본 전달 | 담당 | 수신 |
| 원본 JSON 보존 | 요청 | 담당 |
| 도메인 정규화 | 하지 않음 | 담당 |
| 실패 item 기록 | 하지 않음 | 담당 |
| 나라장터 호출 재시도/백필/수동 실행 흐름 | 담당 | 내부 API 제공 |
| 저장된 원본 정규화 재시도/복구 | 상태 확인 | 담당 |
| 정규화 readiness 확인 | 호출 | 상태 집계 제공 |

이 경계를 유지해야 공고 목록, 면허제한, 참가가능지역, 기초금액, 첨부파일 수집이 같은 방식으로 확장된다.

# Source Payload 정책

## 이 문서를 읽는 법

이 문서는 나라장터 원본 응답을 Mate가 어떻게 저장하고, 처리 상태를 어떻게 표현하는지 정리한 표준 계약이다.

여기서 말하는 `Source Payload`는 "나라장터 API 응답 원본 JSON"이다. 공고 목록, 면허제한, 참가가능지역, 기초금액처럼 API 종류는 달라도 기본 원칙은 같다.

```text
Airflow가 나라장터 API 호출
-> backend에 원본 JSON 저장 요청
-> backend가 원본 보존
-> backend가 도메인 테이블로 정규화
-> 처리 상태와 실패 item을 기록
```

상태명은 모든 source payload 계열에서 같은 의미로 사용한다. 같은 개념에 여러 이름을 쓰지 않기 위해 부분 성공 상태의 표준 용어는 `PARTIALLY_PROCESSED`로 통일한다.

## 기본 구조

나라장터 API 응답은 페이지 단위로 원본 JSON을 저장한다.

예:

- 나라장터 목록 API 1페이지
- 공고 100건 포함
- `bid_notice_source_payloads` 1행
- `payload_json`에 원본 전체 보존

이후 Airflow가 backend의 source payload process API를 명시적으로 호출하고, backend가 원본을 파싱해 `bid_notices` 등 도메인 테이블로 정규화한다.

원본 저장 API는 원본을 안전하게 보존하고 식별자를 반환하는 책임만 가진다. 정규화 실행은 별도 내부 API 호출로 분리한다.

단, 일부 source payload는 구현 단계에 따라 ingest 요청 안에서 원본 저장과 정규화를 함께 수행할 수 있다. 이 경우에도 원칙은 같다. Airflow는 원본 API 호출과 작업 순서를 관리하고, backend는 원본 보존과 도메인 정규화를 담당한다.

## 상태

- `RECEIVED`: 원본 저장 완료
- `PROCESSING`: 정규화 처리 중
- `RETRY_WAIT`: 일시적 시스템 오류로 재시도 대기
- `PROCESSED`: 모든 item 정상 반영
- `PARTIALLY_PROCESSED`: 일부 item은 반영 실패했지만 정상 item은 반영
- `FAILED`: 시스템/DB/코드 오류 등으로 payload 처리 전체 실패

`PROCESSED_WITH_ERRORS`는 예전 일반 공고 source payload에서 쓰던 이름이다. 새 구현과 문서에서는 같은 의미를 `PARTIALLY_PROCESSED`로 표현한다.

## 부분 실패 정책

개별 공고 데이터 오류와 시스템 오류를 구분한다.

- 필수 원본키 누락, 형식 오류: 해당 item만 실패 처리
- 정상 item: 저장
- 일부 실패가 있으면 payload 상태는 `PARTIALLY_PROCESSED`
- DB 연결 실패, SQL 오류, 코드 오류: transaction rollback 후 `FAILED`

예를 들어 한 페이지에 100건이 있고 99건은 정상, 1건만 필수키가 없다면 정상 99건은 저장한다. 실패한 1건은 실패 item으로 기록하고 payload 상태를 `PARTIALLY_PROCESSED`로 둔다.

반대로 JSON envelope 자체가 깨졌거나 DB 오류 때문에 transaction을 보장할 수 없으면 정상 item을 따로 살리지 않고 `FAILED`로 둔다.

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
| task 재시도/백필/수동 실행 흐름 | 담당 | 내부 API 제공 |

이 경계를 유지해야 공고 목록, 면허제한, 참가가능지역, 기초금액, 첨부파일 수집이 같은 방식으로 확장된다.

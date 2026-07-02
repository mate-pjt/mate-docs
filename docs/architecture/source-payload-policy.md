# Source Payload 정책

## 기본 구조

나라장터 API 응답은 페이지 단위로 원본 JSON을 저장한다.

예:

- 나라장터 목록 API 1페이지
- 공고 100건 포함
- `bid_notice_source_payloads` 1행
- `payload_json`에 원본 전체 보존

이후 Airflow가 backend의 source payload process API를 명시적으로 호출하고, backend가 원본을 파싱해 `bid_notices` 등 도메인 테이블로 정규화한다.

원본 저장 API는 원본을 안전하게 보존하고 식별자를 반환하는 책임만 가진다. 정규화 실행은 별도 내부 API 호출로 분리한다.

## 상태

- `RECEIVED`: 원본 저장 완료
- `PROCESSING`: 정규화 처리 중
- `RETRY_WAIT`: 일시적 시스템 오류로 재시도 대기
- `PROCESSED`: 모든 item 정상 반영
- `PROCESSED_WITH_ERRORS`: 일부 item은 반영 실패했지만 정상 item은 반영
- `FAILED`: 시스템/DB/코드 오류 등으로 payload 처리 전체 실패

## 부분 실패 정책

개별 공고 데이터 오류와 시스템 오류를 구분한다.

- 필수 원본키 누락, 형식 오류: 해당 item만 실패 처리
- 정상 item: 저장
- 일부 실패가 있으면 payload 상태는 `PROCESSED_WITH_ERRORS`
- DB 연결 실패, SQL 오류, 코드 오류: transaction rollback 후 `FAILED`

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

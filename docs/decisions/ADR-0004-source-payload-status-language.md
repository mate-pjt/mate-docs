# ADR-0004 Source Payload 상태명을 PARTIALLY_PROCESSED로 통일

## 상태

Accepted

## 배경

Mate는 나라장터 원본 API 응답을 source payload로 저장한 뒤 backend에서 도메인 테이블로 정규화한다.

이때 한 payload 안의 일부 item만 실패하는 상황이 있다.

예를 들어 공고 목록 1페이지에 100건이 있고, 99건은 정상인데 1건만 필수키가 누락될 수 있다. 이 경우 정상 99건까지 버리면 수집률이 낮아진다. 그래서 Mate는 정상 item은 저장하고 실패 item만 따로 기록하는 부분 성공 정책을 사용한다.

기존 문서와 코드에는 이 부분 성공 상태를 나타내는 이름이 섞여 있었다.

- `PROCESSED_WITH_ERRORS`
- `PARTIALLY_PROCESSED`

두 이름은 같은 상황을 가리키지만, 같은 도메인 개념에 여러 단어를 쓰면 Airflow, backend, 운영 문서, 테스트가 서로 다른 계약을 가진 것처럼 보인다.

## 결정

부분 성공 상태의 표준 용어는 `PARTIALLY_PROCESSED`로 통일한다.

`PARTIALLY_PROCESSED`는 "payload 전체가 실패한 것은 아니고, 일부 item은 정상 처리됐다"는 상태를 직접 표현한다.

실패가 있었다는 사실과 상세 원인은 status 이름에 담지 않고 다음 데이터로 표현한다.

- `failed_item_count`
- 실패 item 기록 테이블
- item별 error code
- item별 error message
- raw item JSON

## 상태 의미

| 상태 | 의미 |
|---|---|
| `RECEIVED` | 원본 JSON이 저장됐지만 아직 정규화 결과가 확정되지 않음 |
| `PROCESSING` | backend가 payload를 선점하고 정규화 중 |
| `RETRY_WAIT` | 일시적 시스템 오류로 재시도 대기 |
| `PROCESSED` | 모든 item이 정상 반영됨 |
| `PARTIALLY_PROCESSED` | 일부 item은 정상 반영됐고, 일부 item은 실패 기록으로 남음 |
| `FAILED` | payload 전체 처리가 실패함 |

## 영향

새 코드와 문서는 `PROCESSED_WITH_ERRORS`를 사용하지 않는다.

기존 enum, DB constraint, 테스트에 `PROCESSED_WITH_ERRORS`가 남아 있다면 `PARTIALLY_PROCESSED`로 마이그레이션한다.

Airflow client는 endpoint별 성공 status를 명확히 검증한다. 모든 source payload endpoint에 모든 status를 공통 허용하지 않는다.

## 결과

source payload 부분 성공 상태를 하나의 용어로 설명할 수 있다.

개발자, 운영자, Airflow DAG, backend API, 문서가 같은 단어를 사용하므로 이후 참가가능지역, 기초금액, 첨부파일, AI 파싱 수집에도 같은 패턴을 재사용할 수 있다.

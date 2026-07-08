# Source Payload Normalization

## 1. 기능 목적

Airflow가 수집한 나라장터 원본 JSON을 backend가 안전하게 저장하고, 공고 단위 도메인 데이터로 정규화한다.

이 기능의 목표는 원본 보존, 중복 수집 방지, 부분 실패 추적, 재처리 가능성을 동시에 만족하는 것이다.

확정된 운영 방향에서는 원본 저장과 정규화 실행을 분리한다. Airflow는 먼저 원본 저장 API를 호출하고, 저장된 `sourcePayloadId`를 기준으로 별도 정규화 API를 호출한다.

## 2. 배경 지식

나라장터 목록 API는 page 단위로 여러 공고 item을 내려준다.

한 page 안에는 정상 item과 오류 item이 함께 섞일 수 있다. 예를 들어 100건 중 99건은 정상이고 1건만 필수 원본키가 없을 수 있다.

## 3. 요구사항 해석

원본 JSON은 반드시 보존한다.

정상 item은 최대한 살린다.

개별 item 데이터 오류와 DB/SQL/시스템 오류는 다르게 처리한다.

## 4. 핵심 설계

```mermaid
flowchart TD
    A["Airflow<br/>나라장터 API 호출"] --> B["Backend Ingest API"]
    B --> C["source payload 저장<br/>RECEIVED"]
    C --> P["Airflow<br/>Process API 호출"]
    P --> D["정규화 use case"]
    D --> E["정상 item<br/>bid_notices upsert"]
    D --> F["실패 item<br/>failure table 저장"]
    E --> G["payload 상태 전환"]
    F --> G
```

## 5. 구현 흐름

1. Airflow가 `requestKey`, 요청 파라미터, 원본 payload JSON을 backend ingest API로 보낸다.
2. backend는 `requestKey`로 중복 여부를 확인한다.
3. source payload를 `RECEIVED` 상태로 저장한다.
4. backend는 `sourcePayloadId`, `requestKey`, `status`, `duplicate`를 응답한다.
5. Airflow가 다음 task에서 source payload process API를 호출한다.
6. 정규화 로직이 payload item을 순회한다.
7. 정상 item은 공고 테이블에 upsert한다.
8. 필수키 누락, 형식 오류 같은 item 오류는 failure table에 저장한다.
9. 모든 item 성공이면 `PROCESSED`, 일부 item 실패면 `PARTIALLY_PROCESSED`, 일시적 시스템 오류면 `RETRY_WAIT`, 재시도 한도 초과나 치명 오류면 `FAILED`로 전환한다.

## 6. 주요 설계 결정

개별 item 데이터 오류는 부분 성공으로 처리한다.

DB 연결 실패, SQL 오류, 코드 오류는 payload 전체 실패로 처리한다.

원본 JSON은 항상 보존하여 재처리와 디버깅이 가능하게 한다.

원본 저장 API는 정규화를 자동으로 시작하지 않는다. 정규화 실행 주체는 Airflow의 `normalize_*` task다.

이렇게 나누는 이유:

- Airflow UI에서 수집 단계와 정규화 단계를 따로 확인할 수 있다.
- 면허제한, 참가가능지역 같은 후속 수집 task가 공고 정규화 완료 이후 실행된다.
- 원본 저장 API는 짧고 확실한 책임만 가진다.
- 기존 실패 item 기록, processing token, 상태 전이 정책은 유지할 수 있다.

## 7. 테스트 전략

- 동일 `requestKey` 중복 요청 시 기존 payload를 반환하는지 검증
- malformed item이 있을 때 정상 item은 저장되고 실패 item은 failure table에 남는지 검증
- 모든 item 성공 시 `PROCESSED`로 전환되는지 검증
- 일부 item 실패 시 `PARTIALLY_PROCESSED`로 전환되는지 검증
- DB/SQL 오류 시 transaction rollback과 `FAILED` 전환이 되는지 검증
- process API를 중복 호출해도 같은 payload가 중복 반영되지 않는지 검증
- Airflow가 `PROCESSED`, `PARTIALLY_PROCESSED`, `FAILED` 응답을 구분해 후속 task 여부를 판단할 수 있는지 검증

## 8. 운영/장애 고려

- 실패 item을 구조화해서 저장해야 누락 공고를 추적할 수 있다.
- requestKey는 Airflow 재시도와 중복 수집 방지를 위한 핵심 키다.
- 원본 JSON을 보존해야 나중에 필드 추가, AI 파싱, 재정규화가 가능하다.
- source payload process API는 내부 API로 보호되어야 하며, 사용자 공개 API로 노출하지 않는다.

## 9. 학습 포인트

이 기능은 데이터 ingestion에서 "수집 성공"과 "도메인 반영 성공"을 분리하는 예시다.

또한 batch 처리에서 전체 원자성보다 수집률과 재처리 가능성이 더 중요한 경우가 있다는 점을 보여준다.

## 10. 관련 문서

- [Source Payload 정책](../../architecture/source-payload-policy.md)
- [ADR-0003 Source Payload 부분 성공 처리](../../decisions/ADR-0003-source-payload-partial-success.md)
- [ADR-0004 Source Payload 상태명 통일](../../decisions/ADR-0004-source-payload-status-language.md)
- [source-payload-normalization archived workboard](../../../workboard/source-payload-normalization.md)

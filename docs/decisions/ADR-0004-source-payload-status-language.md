# ADR-0004 Source Payload 처리 상태 용어를 공통 언어로 통일

## 상태

Accepted

## 상황과 문제

Source Payload 종류마다 처리 상태 이름과 부분 성공의 표현이 다르면 같은 운영 화면과 readiness 집계가 상태를 서로 다르게 해석한다. 과거의 `PROCESSED_WITH_ERRORS`와 `PARTIALLY_PROCESSED`도 둘 다 “일부는 반영됐지만 실패 item이 있다”는 뜻으로 사용되어 migration, Kotlin enum과 API 문서 사이에 번역이 필요했다.

또한 상태가 무엇의 상태인지 분명해야 한다. 원본 JSON은 접수 때 보존되며, 이후의 상태는 원본 존재 여부나 공고의 업무 상태가 아니라 **processing Job의 실행 수명주기와 결과**를 나타낸다.

## 검토한 대안

### Payload 종류마다 상태 이름을 유지

각 handler의 역사와 특수성을 보존하지만 공통 worker, readiness와 운영 지표가 매번 번역해야 한다.

### 오류가 하나라도 있으면 모두 `FAILED`

표현은 단순하지만 정상 item을 반영한 부분 성공과 아무 결과도 반영하지 못한 실패를 구분하지 못한다.

### 공통 상태와 별도 처리 건수 사용

Job의 큰 수명주기는 통일하고 세부 결과는 성공·실패·제외 건수와 failure 기록으로 설명할 수 있다.

## 결정

모든 Source Payload processing Job은 다음 여섯 상태를 같은 의미로 사용한다.

| 상태 | 의미 |
|---|---|
| `RECEIVED` | Job과 원본 접수가 commit됐고 아직 처리권을 얻지 않음 |
| `PROCESSING` | 한 worker가 token으로 처리권을 보유함 |
| `RETRY_WAIT` | 일시 오류 뒤 저장된 다음 시도 시각을 기다림 |
| `PROCESSED` | 실패 item 없이 처리 또는 의도적 제외를 완료함 |
| `PARTIALLY_PROCESSED` | Payload별 부분 성공 계약에 따라 일부 결과와 item 실패가 함께 보존됨 |
| `FAILED` | 정상 반영 없이 실패했거나 재시도를 소진함 |

`RECEIVED`, `PROCESSING`, `RETRY_WAIT`는 진행 상태이고 나머지 셋은 terminal 상태다. Readiness와 복구 scheduler는 개별 원본 테이블의 옛 상태가 아니라 이 공통 Job 상태를 기준으로 판단한다.

상태 하나에 모든 세부 의미를 넣지 않는다. `itemCount`, `successCount`, `failureCount`, `excludedCount`, 시도 횟수, 오류 요약과 item failure가 상태를 보충한다. `PARTIALLY_PROCESSED`의 payload별 정확한 판정은 [ADR-0003](ADR-0003-source-payload-partial-success.md)을 따른다.

기존 `PROCESSED_WITH_ERRORS` 이름은 DB migration에서 `PARTIALLY_PROCESSED`로 변경했다. 새 schema, enum, API와 문서는 옛 이름을 호환용 별칭으로 계속 노출하지 않는다. 과거 기록을 설명할 때만 이전 명칭이었다고 밝힌다.

Domain 상태와 이 상태를 섞지 않는다. 예를 들어 공고의 게시·마감·개찰 상태나 회사 인증 상태는 별도 업무 개념이다. Source Payload 원본도 processing 실패 때문에 삭제하거나 “실패한 원본”으로 다시 정의하지 않는다.

## 결과와 대가

좋아지는 점:

- Worker, scheduler, readiness, API와 운영 문서가 같은 상태 전이를 말한다.
- 부분 성공과 전체 실패를 서로 다른 지표와 대응 절차로 다룰 수 있다.
- 원본 보존, 처리 실행과 domain 업무 상태의 책임이 분리된다.
- 새 payload type도 공통 복구와 집계 규칙을 재사용한다.

감수하는 점:

- 상태만으로 실패 규모와 제외 이유를 알 수 없어 처리 건수와 failure를 함께 봐야 한다.
- `PARTIALLY_PROCESSED`의 세부 허용 조건은 payload type별 계약을 확인해야 한다.
- DB constraint, Kotlin enum, serializer, 집계와 문서를 함께 바꿔야 용어가 다시 갈라지지 않는다.

## 현재 구현 근거

- 공통 `NaraSourcePayloadJobStatus` enum과 processing Job table이 여섯 상태를 사용한다.
- Migration은 저장된 `PROCESSED_WITH_ERRORS`를 `PARTIALLY_PROCESSED`로 바꾸고 이전 이름을 제거했다.
- DB constraint는 terminal count 합계, `PROCESSED`의 실패 0건과 payload별 부분 성공 조건을 검사한다.
- Worker recovery와 readiness query는 공통 상태를 pending, retry 가능, 부분 성공과 전체 실패로 집계한다.
- Enum, finalizer, persistence와 readiness test가 같은 이름과 전이 의미를 검증한다.

## 관련 문서

- [Source payload 처리](../runtime/collection/source-payload-processing.md)
- [Source payload 복구와 readiness](../runtime/collection/recovery-and-readiness.md)
- [ADR-0003 Source Payload 부분 성공 처리](ADR-0003-source-payload-partial-success.md)
- [ADR-0006 Backend 소유 비동기 처리](ADR-0006-backend-owned-async-source-payload-processing.md)

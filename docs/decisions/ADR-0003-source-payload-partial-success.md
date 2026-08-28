# ADR-0003 Source Payload를 item 단위로 격리해 부분 성공 처리

## 상태

Accepted

## 상황과 문제

나라장터 API의 한 Source Payload에는 여러 item이 들어온다. Source Payload는 외부 응답 원본이고, item은 그 응답 안의 개별 공고·제한·금액·결과 자료다.

한 item의 날짜나 코드가 잘못됐다는 이유로 같은 응답의 정상 item까지 버리면 수집 결과가 불필요하게 줄어든다. 반대로 실패 item을 조용히 건너뛰면 운영자가 누락을 알 수 없고 재현할 증거도 없다. 응답 JSON 자체가 깨졌거나 저장 transaction이 실패한 경우는 특정 item만의 오류와도 다르다.

정상 자료를 최대한 반영하면서 실패 범위와 완료 의미를 정확히 남기는 계약이 필요했다.

## 검토한 대안

### 한 item이라도 실패하면 전체 rollback

원자성은 단순하지만 독립적인 정상 item을 함께 잃는다. 이후 재처리해도 같은 영구 데이터 오류 때문에 전체가 반복 실패할 수 있다.

### 실패 item을 기록 없이 제외

처리는 계속되지만 성공률, 누락 원인과 재처리 필요성을 판단할 수 없다.

### item별 격리와 집계된 최종 상태

정상 item을 반영하고 실패 item의 증거를 보존할 수 있다. 대신 item 결과와 Job 상태의 불변식을 관리해야 한다.

## 결정

구조적으로 읽을 수 있는 Source Payload는 item별로 해석하고, 한 item의 영구 데이터 오류가 다른 item 처리를 중단시키지 않게 한다.

각 item은 다음 셋 중 하나로 집계한다.

- 성공: domain 결과를 반영했거나 같은 결과가 이미 있어 멱등하게 완료했다.
- 실패: 현재 item을 해석하거나 반영할 수 없으며 오류 증거를 남겼다.
- 제외: collection run의 요청 범위 밖처럼 의도적으로 처리 대상에서 뺐다. 제외는 성공도 실패도 아니다.

Worker는 계산 중 item 실패를 모으고, 마지막 짧은 transaction에서 domain upsert, item 실패 기록, 성공·실패·제외 건수와 Job terminal 상태를 함께 저장한다. 따라서 결과만 반영되고 Job은 처리 중인 상태나, 완료 상태인데 실패 기록이 없는 상태를 만들지 않는다.

일반적인 최종 상태는 다음과 같다.

| 결과 | 상태 |
|---|---|
| 실패 item이 없음 | `PROCESSED` |
| 성공 item과 실패 item이 모두 있음 | `PARTIALLY_PROCESSED` |
| 성공 item이 없고 실패 item이 있음 | `FAILED` |

Terminal 상태에서는 `itemCount = successCount + failureCount + excludedCount`가 성립해야 한다. 정상적인 빈 응답은 item과 실패가 모두 0인 `PROCESSED`다.

현재 구매품목(`PURCHASE_ITEM`) 처리는 명시적인 예외다. 페이지 구조를 끝까지 읽고 품목별 원본 증거를 보존했다면 모든 품목이 item 실패여도 `PARTIALLY_PROCESSED`로 닫을 수 있다. 이 예외는 공통적인 “성공 0건이면 항상 FAILED” 규칙으로 일반화하지 않으며 DB 제약에도 payload type별로 드러낸다.

JSON envelope 자체를 읽을 수 없거나 Job/원본 연결 불변식이 깨진 오류는 item 격리 대상이 아니며 `FAILED`다. 일시적인 DB·lock 오류는 결과를 일부 commit하지 않고 rollback한 뒤 `RETRY_WAIT`로 보내며, 허용한 시도를 소진하면 `FAILED`로 닫는다.

## 결과와 대가

좋아지는 점:

- 한 잘못된 item 때문에 같은 응답의 정상 자료를 잃지 않는다.
- 실패 item, 단계와 원인을 원본에 연결해 조사하고 다시 처리할 수 있다.
- Readiness가 부분 성공과 전체 실패를 구분할 수 있다.
- 제외 건수를 별도로 두어 요청 범위 밖 자료를 데이터 오류로 오해하지 않는다.

감수하는 점:

- 호출자는 HTTP 접수 성공과 item 처리 완료를 구분해야 한다.
- Payload handler마다 같은 count와 terminal 상태 불변식을 지켜야 한다.
- 일부 domain 결과가 이미 반영된 상태를 UI와 운영 지표에서 설명해야 한다.
- 구매품목의 예외처럼 payload type별 의미 차이를 공통 상태만 보고 추측하면 안 된다.

## 현재 구현 근거

- 공통 processing Job은 item, 성공, 실패와 제외 건수를 저장하고 terminal count 제약을 적용한다.
- 공고, 면허, 참가가능지역, 기초금액과 결과 finalizer는 item 실패를 격리하고 결과·실패 기록·Job 상태를 한 transaction에서 확정한다.
- 구매품목 migration과 finalizer는 전 품목 실패를 허용하는 부분 성공 예외를 명시한다.
- Readiness 집계는 부분 성공 Job 수와 실패 item 수를 별도로 반환한다. 전체 실패 Job은 성공 완료의 근거가 아니며, operation별 정책에 따라 완료 요청 전에 복구를 요구하거나 complete 단계에서 `PARTIALLY_FAILED` 또는 `FAILED`로 확정한다.
- Finalizer와 persistence test는 count 불변식, 원자적 완료와 상태 선택을 검증한다.

## 관련 문서

- [Source payload 처리](../runtime/collection/source-payload-processing.md)
- [Source payload 복구와 readiness](../runtime/collection/recovery-and-readiness.md)
- [ADR-0004 Source Payload 상태 용어 통일](ADR-0004-source-payload-status-language.md)
- [ADR-0006 Backend 소유 비동기 처리](ADR-0006-backend-owned-async-source-payload-processing.md)

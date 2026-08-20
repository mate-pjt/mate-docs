# 공고 기초금액과 A값 도메인

> 이 문서는 나라장터 공사 공고의 기초금액과 A값 관련 정보를 Mate에서 어떻게 이해하고 저장하는지 설명한다. 금액 계산식을 구현하는 문서가 아니라, 공개 전 상태와 불완전한 응답까지 포함해 어떤 사실을 보존할지 정하는 기준 문서다.

## 1. 한 줄 설명

기초금액은 예정가격을 만들기 위한 출발 금액이고, A값은 입찰가격을 평가할 때 별도로 보호하는 비용 항목의 묶음이다.

Mate는 두 값을 단순한 숫자 하나로 보지 않는다.

```text
공고는 저장됐지만 기초금액은 아직 공개되지 않을 수 있다.
기초금액은 공개됐지만 A 적용 여부가 빠질 수 있다.
A 적용 공고지만 일부 구성 금액이 늦게 공개될 수 있다.
```

그래서 기초금액 공개 상태와 A 정보 획득 상태를 따로 관리한다.

## 2. 실제 업무 흐름으로 이해하기

공고가 먼저 올라오고 기초금액이 나중에 공개되는 경우를 생각해보자.

```text
09:00 공고 등록
09:30 기초금액 공개
09:35 A 구성항목 확인
```

09:00에는 공고 자체는 보여줄 수 있지만 기초금액을 확정해서 보여줄 수 없다. 이때 Mate는 `0원`을 저장하지 않는다. 아직 확인하지 못했다는 상태를 저장한다.

```text
공고 42
기초금액 상태 = UNCHECKED
A 획득 상태 = WAITING_BASE_AMOUNT
```

09:30에 기초금액 120,000,000원이 공개되면 기초금액 상태는 `PUBLISHED`가 된다. 같은 응답에서 A 적용 여부와 구성항목까지 모두 확인되면 A 상태도 `PUBLISHED`가 된다.

반대로 기초금액만 정상인데 A 적용 여부가 빠졌다면 이렇게 남긴다.

```text
기초금액 상태 = PUBLISHED
A 획득 상태 = APPLICABILITY_UNKNOWN
```

기초금액까지 없었던 것처럼 되돌리지 않는다. 확인한 사실과 아직 모르는 사실을 분리하기 위해서다.

## 3. 핵심 용어

| 용어 | 쉬운 설명 | Mate에서의 의미 |
|---|---|---|
| 추정가격 | 발주기관이 예상한 사업 규모를 나타내는 금액. 일반적으로 부가가치세를 제외한 금액을 사용한다. | 공사 규모와 적용할 심사 규칙을 이해하는 참고 값 |
| 기초금액 | 발주기관이 조사하고 공개한 가격 기준 | 복수예비가격과 예정가격을 만드는 출발 금액 |
| 복수예비가격 | 기초금액 주변에 만들어 둔 여러 후보 가격 | 참가자가 선택할 예정가격 후보 |
| 예정가격 | 선택된 예비가격 일부를 평균해 확정한 평가 기준 | 실제 입찰가격을 평가할 때 사용하는 기준 |
| 입찰가격 | 업체가 이 공사를 수행하겠다고 제출한 금액 | 예정가격, 낙찰하한율과 함께 평가하는 업체 제안 가격 |
| 낙찰하한율 | 지나치게 낮은 가격을 걸러내기 위한 최소 비율 | 투찰 가능 금액을 판단할 때 사용하는 공개 기준 |
| A값 | 가격 경쟁으로 함부로 낮추지 않도록 별도로 보는 공식 비용 항목의 묶음 | 구성항목을 저장하되 MAT-41에서는 최종 합계를 계산하지 않음 |
| 입찰분류번호 | 같은 공고 응답 안의 가격 분류 식별값 | 현재 확인된 공사 데이터의 `0`만 정규화하고 다른 값은 검토 대상으로 남김 |

기초금액과 예정가격은 같은 값이 아니다.

```text
기초금액
-> 복수예비가격 후보 생성
-> 참가자 선택
-> 선택된 후보 평균
-> 예정가격 확정
```

## 4. 기초금액과 A값을 나눈 이유

기초금액과 A 정보는 공개 시점과 완성 시점이 같지 않을 수 있다.

| 확인 결과 | 기초금액 | A 정보 |
|---|---|---|
| 아직 기초금액 응답이 없음 | 미공개 | 판단할 수 없음 |
| 기초금액은 있지만 A 적용 여부가 없음 | 공개됨 | 적용 여부 미확인 |
| A 적용 여부가 `N` | 공개됨 | 적용 대상 아님 |
| A 적용 여부가 `Y`, 구성항목 완전 | 공개됨 | 정상 획득 |
| A 적용 여부가 `Y`, 일부 구성항목 누락 | 공개됨 | 복구 필요 |

하나의 `hasAValue` boolean으로는 이 차이를 표현할 수 없다. `false`만 보고는 다음 셋을 구분할 수 없기 때문이다.

```text
A가 적용되지 않는 공고
A 적용 여부를 아직 확인하지 못한 공고
A가 적용되지만 구성항목이 덜 온 공고
```

Mate의 목록과 상세 조회는 `hasAValue` 대신 기초금액 공개 상태와 A 획득 상태를 제공한다.

## 5. 상태 모델

### 5.1 기초금액 공개 상태

| 상태 | 의미 |
|---|---|
| `UNCHECKED` | 아직 기초금액을 받지 못했고 자동 재확인 대상이다. |
| `PUBLISHED` | 기초금액이 공개되어 공식 값을 저장했다. |
| `RECHECK_EXHAUSTED` | 입찰마감 후 30일까지 확인했지만 받지 못해 자동 재확인을 종료했다. |

`RECHECK_EXHAUSTED`는 데이터를 영원히 포기했다는 뜻이 아니다. 이후 일반 수집이나 수동 백필에서 정상 값이 발견되면 `PUBLISHED`로 복구할 수 있다.

### 5.2 A 정보 획득 상태

| 상태 | 의미 |
|---|---|
| `WAITING_BASE_AMOUNT` | 기초금액을 받지 못해 A 적용 여부도 판단하지 못했다. |
| `APPLICABILITY_UNKNOWN` | 기초금액은 저장했지만 A 적용 여부 필드를 확인하지 못했다. |
| `NOT_APPLICABLE` | 나라장터가 A 적용 대상이 아니라고 응답했다. |
| `PUBLISHED` | A 적용 공고이며 현재 승인된 공식 구성항목을 정상 저장했다. |
| `RECONCILIATION_REQUIRED` | A 적용 공고지만 공식 구성항목이 누락되거나 유효하지 않아 복구가 필요하다. |
| `RECHECK_EXHAUSTED` | 입찰마감 후 30일까지 A 정보를 완성하지 못해 자동 확인을 종료했다. |

### 5.3 A 합계 계산 상태

A 정보 획득과 A 합계 계산은 다른 일이다.

```text
공식 구성항목을 모두 저장함
!=
우리 서비스가 특정 규칙 버전으로 최종 A 합계를 계산함
```

DB에는 향후 계산을 위한 `NOT_REQUESTED`, `CALCULATED`, `CALCULATION_FAILED` 상태를 준비했다. MAT-41에서는 구성항목만 저장하고 계산 상태는 `NOT_REQUESTED`로 유지한다.

## 6. 공고가 저장될 때 만드는 기본 상태

공고 목록 worker가 새 공고를 저장하면 같은 트랜잭션에서 기초금액과 A 상태 행도 만든다.

```text
bid_notices
id = 42
bid_ntce_no = R26BK000001
bid_ntce_ord = 000

bid_notice_base_amounts
bid_notice_id = 42
publication_status = UNCHECKED
next_check_at = 공고 저장 시각

bid_notice_a_values
bid_notice_id = 42
acquisition_status = WAITING_BASE_AMOUNT
calculation_status = NOT_REQUESTED
next_check_at = NULL
```

A는 기초금액을 받기 전까지 독립적으로 재확인하지 않는다. 공고를 다시 수집해도 이미 공개된 금액이나 재확인 일정은 초기화하지 않는다.

## 7. 데이터 관계

```mermaid
erDiagram
    BID_NOTICES ||--|| BID_NOTICE_BASE_AMOUNTS : "현재 기초금액"
    BID_NOTICES ||--|| BID_NOTICE_A_VALUES : "현재 A 상태"
    BID_NOTICE_A_VALUES ||--o{ BID_NOTICE_A_VALUE_COMPONENTS : "공고별 구성금액"
    BID_NOTICE_A_VALUE_COMPONENT_DEFINITIONS ||--o{ BID_NOTICE_A_VALUE_COMPONENTS : "항목 의미와 적용 규칙"
    BID_NOTICE_BASE_AMOUNT_SOURCE_PAYLOADS ||--o{ BID_NOTICE_BASE_AMOUNT_SOURCE_PAYLOAD_FAILURES : "item 실패"
    BID_NOTICE_BASE_AMOUNT_SOURCE_PAYLOADS ||--o{ BID_NOTICE_A_VALUE_COMPONENTS : "근거 원문"
```

역할은 다음처럼 나뉜다.

| 저장 영역 | 책임 |
|---|---|
| `bid_notice_base_amount_source_payloads` | 나라장터 응답 JSON과 요청 조건을 원본 그대로 보존 |
| `bid_notice_base_amounts` | 공고별 현재 기초금액과 공개 상태 |
| `bid_notice_a_values` | 공고별 A 적용 여부, 획득 상태와 향후 계산 상태 |
| `bid_notice_a_value_component_definitions` | A 구성항목의 공식 의미와 적용 기간 |
| `bid_notice_a_value_components` | 승인된 정의를 특정 공고에 적용한 금액과 포함 여부 |

## 8. 공고 연결 기준

기초금액과 A 응답은 다음 두 값으로 전체 활성 공고에서 연결한다.

```text
bidNtceNo + bidNtceOrd
```

`collectionRunId`는 어떤 수집 실행에서 원문과 Job이 생겼는지 추적하고 readiness와 완료를 집계하는 값이다. 현재 Run에서 발견된 공고만 기초금액 연결 대상으로 제한하지 않는다.

예를 들어 Run 700이 과거 공고 42의 기초금액을 다시 수집했다면 정상적으로 공고 42를 갱신할 수 있다.

이 규칙은 면허제한과 참가가능지역의 Run 범위 정책을 바꾸지 않는다. 두 보강 정보는 현재 Run 공고 목록을 기준으로 처리한다.

## 9. A 구성항목

현재 공식 구성항목은 여덟 개다.

| 구성항목 | 포함 방식 |
|---|---|
| 국민연금보험료 | A 적용 공고에서 항상 포함 |
| 국민건강보험료 | A 적용 공고에서 항상 포함 |
| 노인장기요양보험료 | A 적용 공고에서 항상 포함 |
| 퇴직공제부금비 | A 적용 공고에서 항상 포함 |
| 산업안전보건관리비 | A 적용 공고에서 항상 포함 |
| 안전관리비 | A 적용 공고에서 항상 포함 |
| 품질관리비 | 나라장터의 적용 여부 flag에 따라 포함 |
| 표준시장단가금액 | 나라장터의 적용 여부 flag에 따라 포함 |

금액 문자열 `"0"`은 정상적인 0원이다. 빈 문자열이나 누락은 0원으로 추측하지 않는다.

환경보전비와 하도급대금지급보증수수료도 기초금액 API에 포함될 수 있지만, 현재 공식 A 구성항목은 아니다. 이 값들은 기초금액 관련 비용으로 별도 저장한다.

나라장터가 앞으로 새로운 필드를 추가해도 자동으로 A에 합산하지 않는다. 처음 보는 필드는 `NEEDS_REVIEW` 후보로만 남기고, 사람이 공식 문서를 확인해 승인한 뒤 기존 원문을 제한된 batch로 다시 처리한다. 자세한 결정은 [ADR-0007 A 구성항목 정의를 테이블과 승인 절차로 관리](../decisions/ADR-0007-a-value-component-governance.md)에서 다룬다.

## 10. 재확인 규칙

Backend는 상태와 다음 확인 시각을 관리한다.

```text
입찰마감 전
-> 10분 뒤 다시 확인

입찰마감 후부터 30일까지
-> 하루 뒤 다시 확인

입찰마감 후 30일째에도 값이 없음
-> RECHECK_EXHAUSTED
```

기초금액이 없거나 A 적용 여부를 모르면 기초금액 API를 다시 확인한다. 기초금액은 공개됐지만 A 구성항목만 불완전하면 A 전용 API를 확인한다.

자동 재확인은 Backend가 현재 상태에서 최대 100개 대상을 선택하고, 대상이 있을 때만 Collection Run과 Run별 target snapshot을 같은 transaction에서 만든다. Pipeline은 Backend가 확정한 `(bidNoticeId, targetType)` 목록과 canonical requestKey로만 나라장터 단건 API를 호출한다.

재확인 대상 하나는 나라장터 단건 호출 하나를 뜻한다. 나라장터 정상 응답 JSON 내부의 데이터 행인 item과 구분한다. 호출 자체가 실패하면 처리할 item은 없으며, 원문 내부 item 실패가 아니라 외부 호출 실패 대상으로 기록한다.

Run snapshot에는 선택 당시 `nextCheckAt`을 보존한다. 같은 Run의 대상 목록은 바꾸지 않으며 성공 원문 또는 외부 호출 실패 중 하나가 모든 대상에 연결되어야 operation 완료를 판단할 수 있다. 원문 도착은 처리 성공이 아니므로 연결된 Processing Job도 모두 terminal인지 별도로 확인한다.

모든 대상이 성공하면 operation은 `COMPLETED`, 성공 원문과 외부 호출 실패가 섞이면 `PARTIALLY_FAILED`, 성공 원문 없이 모든 대상 호출이 실패하면 `FAILED`다. 전부 외부 실패한 Run에는 원문과 Processing Job이 없으므로 operation의 `source_payload_count`는 0이고, 외부 호출 실패 대상 수는 Run target snapshot에서 별도로 집계한다.

원문 내부 item 일부 실패와 나라장터 단건 호출 실패는 원인이 다르다. 전자는 도착한 JSON의 item 처리 결과에, 후자는 원문이 도착하지 않은 target의 기술 failure event에 남긴다. 두 원인이 함께 존재하면 operation 요약은 `PARTIALLY_FAILED`다.

네트워크 오류나 HTTP 오류는 업무 상태를 바꾸지 않는다. API 호출 자체가 성공하지 않았으므로 "공개되지 않았다"고 결론 낼 수 없기 때문이다.

마감일이 없는 공고는 임의 날짜를 만들지 않는다. 재확인 대상에서 제외하고 집계된 경고를 남기며, 마감일이 보완되면 기존 상태로 다시 대상이 된다.

## 11. 값이 수정되거나 늦게 도착할 때

기초금액 API 응답은 나라장터 입력 시각인 `inptDt`로 최신성을 비교한다.

```text
더 최신 응답 -> 현재 값 갱신
더 오래된 응답 -> 현재 값을 되돌리지 않음
같은 시각, 같은 값 -> 멱등 처리
같은 시각, 다른 값 -> 자동 덮어쓰기 금지, item 실패 기록
```

A 전용 API는 원문을 가져온 시각을 기준으로 최신성을 비교한다. A 전용 API가 이미 보완한 구성항목을 늦게 도착한 기초금액 응답의 빈 값으로 지우지 않는다.

정정공고로 공고차수가 증가하면 별도 공고와 별도 기초금액/A 상태로 저장한다.

현재 확인된 공사 기초금액 데이터에서는 입찰분류번호 `0`만 관찰됐다. `0`이 아닌 값이나 빈 값은 기존 값을 덮어쓰지 않고 원문과 실패 기록으로 남긴다. 실제 다중 분류 사례가 확인되면 공고와 기초금액의 N:1 모델을 별도 설계한다.

## 12. 사용자 화면에서 보장하는 것

목록과 상세 조회는 다음 값을 새 상태 테이블에서 읽는다.

```text
basePrice
pureConstructionCost
baseAmountPublicationStatus
aValueAcquisitionStatus
```

`PUBLISHED`가 아닌 기초금액에 임의의 0원을 채우지 않는다. 상태 행이 없거나 `PUBLISHED`인데 필수 값과 출처가 없는 경우는 데이터 불변식 오류로 처리한다.

현재 화면과 API가 보장하지 않는 것은 다음과 같다.

- 최종 A 합계 자동 계산
- 예정가격 예측
- 낙찰 가능 가격 추천
- 법적 적격심사 통과 확정

## 13. 결정된 것

- 공고 저장 시 기초금액과 A 기본 상태 행을 함께 만든다.
- 기초금액 공개 상태와 A 획득 상태를 분리한다.
- 기초금액/A item은 전체 활성 공고에서 공고번호와 차수로 연결한다.
- `collectionRunId`는 실행 추적과 Job 집계에 유지하되 공고 연결 범위로 사용하지 않는다.
- 원문 JSON과 item 실패를 보존한다.
- 기초금액과 A 구성항목은 추측해서 채우지 않는다.
- 알려지지 않은 필드는 사람 승인 전까지 현재 A 결과에 반영하지 않는다.
- 자동 재확인은 입찰마감 후 30일까지 수행하고, 늦은 정상 데이터는 종료 상태에서도 복구할 수 있다.
- 자동 재확인 대상 선택, Collection Run과 Run별 target snapshot은 Backend가 한 transaction에서 확정한다.
- 한 자동 재확인 Run은 최대 100개 `(bidNoticeId, targetType)` 대상을 처리한다.
- 모든 target 결과 도착과 모든 원문 Processing Job terminal을 따로 검산한 뒤 operation을 완료한다.
- 정상 대상과 외부 호출 실패 대상이 섞이면 `PARTIALLY_FAILED`, 정상 대상 없이 모두 외부 호출에 실패하면 `FAILED`다.
- 목록과 상세 조회는 boolean 대신 공개 상태와 획득 상태를 제공한다.

## 14. 아직 결정하지 않은 것

- A 합계를 어떤 공식 규칙 버전으로 계산하고 노출할지
- 사용자 화면에서 A 구성항목을 어느 수준까지 보여줄지
- 기초금액과 A를 이용한 투찰가 분석 기능의 범위

## 15. 관련 문서

- [기초금액 비동기 처리와 운영 흐름](../architecture/base-amount-processing.md)
- [나라장터 원본 처리 Job 아키텍처](../architecture/nara-source-payload-processing-jobs.md)
- [ADR-0005 Window 기반 보강 수집과 Collection Run 사용](../decisions/ADR-0005-window-collection-run-pattern.md)
- [ADR-0007 A 구성항목 정의를 테이블과 승인 절차로 관리](../decisions/ADR-0007-a-value-component-governance.md)

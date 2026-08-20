# 공고 기초금액과 A값 도메인

> 이 문서는 나라장터 공사·물품·용역 공고의 기초금액과 공사 A값을 Mate에서 어떻게 이해하고 보존하는지 설명한다. 금액 계산식이 아니라 공개 전 상태, 분류별 값, 불완전한 응답과 재확인까지 같은 언어로 판단하기 위한 기준 문서다.

## 1. 한 줄 설명

기초금액은 예정가격을 만들기 위한 출발 금액이며, 공사는 공고 전체 값 하나를, 물품·용역은 한 공고 안의 분류별 값을 가질 수 있다. A값은 공사 입찰가격 평가에서 별도로 보호하는 공식 비용 항목의 묶음이다.

Mate는 이 정보를 숫자 한 칸으로만 보지 않는다.

```text
공고는 저장됐지만 기초금액은 아직 공개되지 않을 수 있다.
물품·용역 공고 하나에 여러 입찰분류번호의 기초금액이 올 수 있다.
기초금액은 공개됐지만 공사 A 적용 여부나 구성항목이 덜 올 수 있다.
```

그래서 공고 단위 수집 상태, `NOTICE` 또는 `CLASSIFICATION` 공식 값, 공사 A 획득 상태를 분리한다.

## 2. 실제 업무 흐름으로 이해하기

공사 공고는 보통 공고 전체를 대표하는 기초금액 하나를 가진다.

```text
09:00 공사 공고 등록
09:30 bidClsfcNo=0 기초금액 공개
09:35 A 구성항목 확인
```

09:00에는 0원을 채우지 않고 아직 확인하지 못했다는 상태를 남긴다. 09:30의 공사 `bidClsfcNo=0`은 공고 전체 `NOTICE` 값으로 저장한다. 같은 응답이나 A 전용 응답에서 A 정보를 완성하면 공사 A 상태도 별도로 전진한다.

물품 공고는 같은 공고 안에 여러 분류가 함께 올 수 있다.

```text
물품 공고 77
bidClsfcNo=1  -> 기초금액 10,000,000원
bidClsfcNo=2  -> 기초금액 12,000,000원
```

이 둘은 대표값을 고르는 후보가 아니라 서로 다른 공식 값이다. Mate는 두 행을 모두 보존하며, 사용자가 선택한 분류와 같은 `bidClsfcNo`의 값을 사용한다. 용역도 나라장터가 반환한 분류별 행을 같은 원칙으로 다룬다.

## 3. 핵심 용어

| 용어 | 쉬운 설명 | Mate에서의 의미 |
|---|---|---|
| 업무 유형 | 공고의 업무 구분 | `CONSTRUCTION`, `GOODS`, `SERVICE` 중 하나이며 원문과 실제 공고가 일치해야 한다. |
| 기초금액 | 발주기관이 조사하고 공개한 가격 기준 | 복수예비가격과 예정가격을 만드는 출발 금액 |
| 공고 전체 값 | 한 공고에 공통으로 적용되는 기초금액 | 내부 identity `NOTICE`. 공사 `bidClsfcNo=0`을 이 identity로 해석한다. |
| 입찰분류번호 | 같은 공고 응답 안의 가격 분류 식별값 | 원문 필드 `bidClsfcNo`. 물품·용역의 양의 번호는 내부 identity `CLASSIFICATION`이 된다. |
| 분류별 값 | 공고 안의 특정 입찰분류에 적용되는 기초금액 | `(bidNoticeId, bidClsfcNo)`별 현재 공식 값 |
| A값 | 가격 경쟁으로 함부로 낮추지 않도록 별도로 보는 공식 비용 항목의 묶음 | 공사에만 적용한다. 물품·용역은 `NOT_APPLICABLE`이다. |
| 수집 상태 | 기초금액을 확인했는지와 다시 확인할 시점 | 공고당 하나이며 실제 공식 값과 분리한다. |
| 완전 단건 snapshot | 한 공고의 분류 집합 전체를 신뢰할 수 있는 응답 | 최신 분류 집합을 교체할 수 있는 증거다. |

기초금액과 예정가격은 같은 값이 아니다.

```text
기초금액
-> 복수예비가격 후보 생성
-> 참가자 선택
-> 선택된 후보 평균
-> 예정가격 확정
```

## 4. 업무 유형과 원천 API 계약

기초금액은 세 업무 유형을 지원하지만 A값은 공사만 지원한다.

| 업무 유형 | `BASE_AMOUNT` | `A_VALUE` | 공식 값 identity |
|---|---|---|---|
| `CONSTRUCTION` | 공사 기초금액 API | A 전용 API 허용 | `NOTICE` |
| `GOODS` | 물품 기초금액 API | 허용하지 않음 | `CLASSIFICATION` |
| `SERVICE` | 용역 기초금액 API | 허용하지 않음 | `CLASSIFICATION` |

Pipeline은 모든 신규 원문에 `businessType`과 `sourceOperation`을 명시한다. 원문 JSON과 `bidClsfcNo`는 변형하거나 대표 행으로 축소하지 않고 Backend에 전달한다.

Backend는 다음을 검증한다.

- 원문의 `businessType`이 실제 공고의 불변 업무 유형과 같아야 한다.
- `BASE_AMOUNT`는 세 업무 유형을 허용한다.
- `A_VALUE`는 `CONSTRUCTION`만 허용한다.
- 자동 재확인 target과 수동 요청도 같은 업무 유형을 끝까지 보존한다.
- 기존 업무 유형 누락 원문은 과거 공사 Pipeline 호환 범위에서만 공사로 해석한다.

## 5. 상태 모델

### 5.1 기초금액 공개 상태

공고당 수집 상태는 공식 값의 개수와 별개로 하나다.

| 상태 | 의미 |
|---|---|
| `UNCHECKED` | 아직 기초금액을 받지 못했고 자동 재확인 대상이다. |
| `PUBLISHED` | 하나 이상의 유효한 공식 기초금액을 확인했다. |
| `RECHECK_EXHAUSTED` | 입찰마감 후 30일까지 확인했지만 받지 못해 자동 재확인을 종료했다. |

`RECHECK_EXHAUSTED`는 영구 포기가 아니다. 이후 일반 수집이나 수동 재수집에서 정상 값을 발견하면 `PUBLISHED`로 복구할 수 있다.

### 5.2 A 정보 획득 상태

A 상태는 공사에만 수집 생명주기가 있다.

| 상태 | 의미 |
|---|---|
| `WAITING_BASE_AMOUNT` | 공사 기초금액을 받지 못해 A 적용 여부도 판단하지 못했다. |
| `APPLICABILITY_UNKNOWN` | 공사 기초금액은 저장했지만 A 적용 여부 필드를 확인하지 못했다. |
| `NOT_APPLICABLE` | 공사에서 나라장터가 A 미적용으로 응답했거나, 업무 유형이 물품·용역이다. |
| `PUBLISHED` | A 적용 공사이며 현재 승인된 공식 구성항목을 정상 저장했다. |
| `RECONCILIATION_REQUIRED` | A 적용 공사지만 공식 구성항목이 누락되거나 유효하지 않다. |
| `RECHECK_EXHAUSTED` | 입찰마감 후 30일까지 공사 A 정보를 완성하지 못했다. |

물품·용역은 A 전용 API를 호출하거나 A 구성항목을 만들지 않는다. A 상태는 `NOT_APPLICABLE`, 적용 여부는 `false`, 다음 확인 시각은 없음으로 유지한다.

### 5.3 A 합계 계산 상태

A 정보 획득과 A 합계 계산은 다른 일이다.

```text
공식 구성항목을 모두 저장함
!=
서비스가 특정 규칙 버전으로 최종 A 합계를 계산함
```

현재는 공사 A 구성항목을 보존하지만 최종 합계를 자동 계산하지 않는다. 모르는 구성항목을 임의로 더하지 않는다.

## 6. 공고가 저장될 때 만드는 기본 상태

공고 목록 worker가 새 공고를 저장하면 같은 트랜잭션에서 기초금액 수집 상태와 A 상태를 만든다.

```text
공사
base amount publication = UNCHECKED
A acquisition = WAITING_BASE_AMOUNT

물품·용역
base amount publication = UNCHECKED
A acquisition = NOT_APPLICABLE
```

물품·용역의 `UNCHECKED` 기초금액은 공사와 마찬가지로 자동 재확인 대상이 될 수 있다. 공고를 다시 수집해도 이미 공개된 공식 값이나 재확인 일정을 초기화하지 않는다.

## 7. 데이터 관계

```mermaid
erDiagram
    BID_NOTICES ||--|| BID_NOTICE_BASE_AMOUNT_COLLECTION_STATES : "공고별 수집 상태"
    BID_NOTICES ||--o{ BID_NOTICE_BASE_AMOUNTS : "NOTICE 또는 분류별 공식 값"
    BID_NOTICES ||--|| BID_NOTICE_A_VALUES : "공사 A 상태"
    BID_NOTICE_A_VALUES ||--o{ BID_NOTICE_A_VALUE_COMPONENTS : "공사 A 구성금액"
    BID_NOTICE_BASE_AMOUNT_SOURCE_PAYLOADS ||--o{ BID_NOTICE_BASE_AMOUNTS : "공식 값의 근거 원문"
    BID_NOTICE_BASE_AMOUNT_SOURCE_PAYLOADS ||--o{ BID_NOTICE_BASE_AMOUNT_SOURCE_PAYLOAD_FAILURES : "item 실패"
```

역할은 다음처럼 나뉜다.

| 저장 영역 | 책임 |
|---|---|
| `bid_notice_base_amount_collection_states` | 공고별 공개·재확인 생명주기와 마지막 완전 단건 snapshot 증거 |
| `bid_notice_base_amounts` | `NOTICE` 또는 `CLASSIFICATION` identity별 현재 공식 값과 출처 |
| `bid_notice_base_amount_source_payloads` | 나라장터 응답 JSON, 업무 유형과 요청 조건을 원본 그대로 보존 |
| `bid_notice_base_amount_source_payload_failures` | 원문 item별 정규화 실패와 해당 raw item 증거 |
| `bid_notice_a_values` | 공사 A 적용 여부, 획득 상태와 계산 상태 |
| `bid_notice_a_value_components` | 승인된 공사 A 구성항목의 금액과 포함 여부 |

수집 상태에 값 컬럼을 다시 섞지 않는다. 하나의 공고가 여러 분류별 공식 값을 가질 수 있기 때문이다.

## 8. 공고 연결과 기초금액 identity

원문 item은 공고번호와 공고차수로 활성 공고에 연결한다.

```text
bidNtceNo + bidNtceOrd
```

연결한 공고의 업무 유형은 원문의 `businessType`과 반드시 같아야 한다. 현재 Collection Run에서 처음 발견한 공고만 대상으로 제한하지 않으므로, 과거 공고의 늦은 공식 값도 정상적으로 갱신할 수 있다.

공식 값 identity는 다음과 같다.

```text
공사 raw bidClsfcNo=0
-> NOTICE, bidClassificationNo=NULL

물품·용역 raw bidClsfcNo=양의 10진수
-> CLASSIFICATION, bidClassificationNo=선행 0을 제거한 canonical 문자열
```

물품·용역의 비어 있는 값, 숫자가 아닌 값, 0은 유효한 분류 identity로 추측하지 않고 item 실패로 보존한다. Pipeline은 원문 값을 그대로 전달하고 이 canonical 변환은 Backend 정규화 경계에서만 수행한다.

## 9. 공사 A 구성항목

현재 공식 A 구성항목은 여덟 개다.

| 구성항목 | 포함 방식 |
|---|---|
| 국민연금보험료 | A 적용 공사에서 항상 포함 |
| 국민건강보험료 | A 적용 공사에서 항상 포함 |
| 노인장기요양보험료 | A 적용 공사에서 항상 포함 |
| 퇴직공제부금비 | A 적용 공사에서 항상 포함 |
| 산업안전보건관리비 | A 적용 공사에서 항상 포함 |
| 안전관리비 | A 적용 공사에서 항상 포함 |
| 품질관리비 | 나라장터 적용 여부 flag에 따라 포함 |
| 표준시장단가금액 | 나라장터 적용 여부 flag에 따라 포함 |

금액 문자열 `"0"`은 정상적인 0원이다. 빈 문자열이나 누락은 0원으로 추측하지 않는다.

환경보전비와 하도급대금지급보증수수료는 기초금액 API에 포함될 수 있지만 현재 공식 A 구성항목은 아니다. 처음 보는 필드도 자동 합산하지 않고 사람이 공식 문서를 확인할 검토 후보로만 남긴다.

후보의 승인·거절, 정의 버전과 제한된 원문 재처리 절차는
[ADR-0007 A 구성항목 정의를 테이블과 승인 절차로 관리](../decisions/ADR-0007-a-value-component-governance.md)를 따른다.

## 10. 재확인과 실패 규칙

Backend는 현재 상태와 다음 확인 시각을 기준으로 재확인 target snapshot을 만든다.

```text
입찰마감 전
-> 10분 뒤 다시 확인

입찰마감 후부터 30일까지
-> 하루 뒤 다시 확인

입찰마감 후 30일째에도 값이 없음
-> RECHECK_EXHAUSTED
```

기초금액 재확인은 세 업무 유형 모두 `BASE_AMOUNT`를 사용한다. 공사 기초금액은 공개됐지만 A 구성항목만 불완전할 때만 공사 `A_VALUE` target을 사용한다.

자동 재확인은 Backend가 최대 100개 target을 선택하고, 대상이 있을 때만 Collection Run과 불변 target snapshot을 같은 트랜잭션에서 만든다. Pipeline은 snapshot의 `(bidNoticeId, businessType, targetType)`과 canonical requestKey로만 나라장터 단건 API를 호출한다.

원문 item 실패와 나라장터 호출 실패는 구분한다.

- 원문 item 실패: JSON은 도착했지만 특정 행을 정규화할 수 없다.
- 외부 호출 실패: 원문 자체가 도착하지 않아 처리할 item이 없다.

모든 target이 성공하면 `COMPLETED`, 성공과 외부 호출 실패가 섞이면 `PARTIALLY_FAILED`, 성공 원문 없이 모든 target 호출이 실패하면 `FAILED`다. 원문 도착만으로 완료하지 않고 연결된 Processing Job이 모두 terminal인지도 별도로 확인한다.

네트워크 오류나 HTTP 오류는 “기초금액이 공개되지 않았다”는 도메인 사실로 바꾸지 않는다. 호출 성공과 no-data 응답을 기술 실패와 구분한다.

## 11. 값 최신성과 분류 집합 교체

각 공식 값은 나라장터 입력 시각인 `inptDt`를 source version으로 비교한다.

```text
더 최신 응답 -> 해당 identity의 현재 값 갱신
더 오래된 응답 -> 현재 값을 되돌리지 않음
같은 시각, 같은 값 -> 멱등 처리
같은 시각, 다른 값 -> 자동 덮어쓰기 금지, item 실패
```

값 한 건의 최신성과 “현재 어떤 분류들이 활성인가”는 다른 문제다.

### 11.1 Window 원문

Window는 기간 안에서 관찰한 값을 추가·갱신하지만, 관찰하지 못한 기존 분류를 삭제하지 않는다. 페이지 일부 실패나 기간 조건 때문에 전체 분류 집합이라고 확신할 수 없기 때문이다.

### 11.2 완전 단건 snapshot

물품·용역 단건 응답이 다음 조건을 모두 만족할 때만 whole-set 증거가 된다.

- `BASE_AMOUNT`의 `BID_NOTICE` 요청이다.
- 첫 페이지 하나로 전체 결과를 담았고 `totalCount`, page size와 실제 item 수가 일치한다.
- 요청 공고번호·차수와 모든 item이 일치한다.
- item 실패와 제외가 없다.
- 모든 정상 item이 `CLASSIFICATION` identity다.

마지막 완전 snapshot보다 최신인 경우에만 관찰된 분류 집합으로 활성 상태를 조정한다. 누락된 기존 분류는 비활성화할 수 있고, 다시 관찰한 분류는 활성화한다. 정상 0건은 기존 공식 값을 삭제하지 않고 확인 증거와 재확인 생명주기만 갱신한다.

공사는 완전 단건에서 하나의 `NOTICE` identity만 허용한다. A 전용 응답은 기초금액 분류 집합 교체 근거가 아니다.

## 12. 사용자 화면과 소비자가 보장받는 것

공사 소비자는 `NOTICE` 공식 값을 사용한다. 물품·용역 소비자는 전체 분류 목록 또는 사용자가 선택한 `bidClsfcNo`와 같은 `CLASSIFICATION` 값을 사용한다.

Mate는 다음을 보장한다.

- `PUBLISHED`가 아닌 기초금액에 임의의 0원을 채우지 않는다.
- 물품·용역의 여러 분류 행을 대표값 하나로 축소하지 않는다.
- 분류 선택 없이 임의의 물품·용역 기초금액을 “공고 기초금액”으로 단정하지 않는다.
- A값은 공사에만 적용하며 물품·용역에 공사 A 상태를 노출하지 않는다.

현재 보장하지 않는 것은 다음과 같다.

- 최종 A 합계 자동 계산
- 예정가격 예측
- 낙찰 가능 가격 추천
- 법적 적격심사 통과 확정

## 13. 결정된 것

- 기초금액 수집 상태와 현재 공식 값을 분리한다.
- 공사는 `NOTICE`, 물품·용역은 `CLASSIFICATION` identity를 사용한다.
- Pipeline은 업무별 공식 API를 선택하되 원문과 `bidClsfcNo`를 변형하지 않는다.
- Backend만 업무 유형 정합성, identity와 공식 값을 정규화한다.
- `BASE_AMOUNT`는 세 업무 유형, `A_VALUE`는 공사만 허용한다.
- Window는 기존 분류를 삭제하지 않는다.
- 최신이며 완전한 단건 snapshot만 물품·용역 분류 집합을 교체한다.
- 원문 JSON, item 실패, 외부 호출 실패를 서로 다른 증거로 보존한다.
- 자동 재확인 target과 Processing Job terminal을 모두 검산한 뒤 operation을 완료한다.
- 기초금액과 공사 A 구성항목은 추측해서 채우지 않는다.

## 14. 아직 결정하지 않은 것

- 공사 A 합계를 어떤 공식 규칙 버전으로 계산하고 노출할지
- 사용자 화면에서 공사 A 구성항목을 어느 수준까지 보여줄지
- 분류별 기초금액을 이용한 예정가격·투찰가 분석 범위
- 나라장터가 향후 물품·용역 A 계약을 공식화할 경우의 별도 지원 방식

## 15. 구현 참고

- 공고별 수집 state의 마지막 완전 snapshot 시각과 payload ID는 함께 존재하거나 함께 없어야 한다.
- 활성 `NOTICE` 공식 값은 공고당 최대 한 건이다.
- 활성 `CLASSIFICATION` 공식 값은 `(bidNoticeId, bidClassificationNo)`당 최대 한 건이다.
- source payload, 공통 Processing Job, 자동 target, 수동 request는 같은 `businessType`을 유지한다.
- 같은 Collection Run의 Window page identity에도 업무 유형이 포함되어야 한다.

## 16. 관련 문서

- [기초금액 비동기 처리와 운영 흐름](../architecture/base-amount-processing.md)
- [Airflow 데이터 Pipeline 구조](../architecture/data-pipeline-airflow.md)
- [나라장터 원본 처리 Job 아키텍처](../architecture/nara-source-payload-processing-jobs.md)
- [원문 보존 정책](../architecture/source-payload-policy.md)
- [ADR-0005 Window 기반 수집과 Collection Run 사용](../decisions/ADR-0005-window-collection-run-pattern.md)
- [ADR-0007 A 구성항목 정의를 테이블과 승인 절차로 관리](../decisions/ADR-0007-a-value-component-governance.md)

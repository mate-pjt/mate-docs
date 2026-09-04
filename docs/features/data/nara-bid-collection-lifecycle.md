# 나라장터 공고 수집부터 추천 데이터까지

> 이 문서는 새 동료, 기획자, 개발자가 Mate의 나라장터 데이터 흐름을 한 번에 이해하기 위한 기능 해설서다. 현재 작업 상태는 Linear에서 관리하며, 여기에는 반복해서 참고할 도메인 의미와 처리 원칙만 남긴다.

## 1. 한 줄로 보는 시스템

Mate는 나라장터 API 응답을 바로 사용자 화면에 보여주지 않는다.

```text
나라장터 원본 수집
-> 원본 JSON 보존
-> Mate 도메인으로 정규화
-> 공고별 업종·면허·참가가능지역 연결
-> 성공·실패·미수집 상태 확정
-> 업무 유형별 필수 수집이 실제로 한 번씩 끝났는지 확인
-> 사용자 공개 확정
-> 검색과 추천 API에서 조회
```

이렇게 나누는 이유는 나라장터 데이터가 다음 특성을 가지기 때문이다.

- 공고 기본 정보와 참가 자격 정보가 서로 다른 API에 흩어져 있다.
- 한 API 응답이 여러 페이지로 나뉜다.
- 동일한 공고가 정정·재수집될 수 있다.
- 정상 item과 잘못된 item이 한 페이지에 함께 올 수 있다.
- 보강 API에 row가 없다는 사실도 중요한 결과다.
- 나라장터 지역명과 현재 행정구역명이 다를 수 있다.
- API 호출은 성공했지만 Mate 정규화가 실패할 수 있다.

## 2. Airflow와 Backend의 역할

두 시스템의 경계는 단순하다.

| 책임 | Airflow (`mate-pipelines`) | Backend (`mate-backend`) |
|---|---|---|
| 언제 실행할지 | 담당 | 담당하지 않음 |
| 나라장터 API 호출 | 담당 | 하지 않음 |
| 페이지 계산·재시도·백필 | 담당 | 요청 멱등성 제공 |
| 원본 JSON 전달 | 담당 | 수신·저장 |
| 도메인 해석 | 하지 않음 | 담당 |
| DB 쓰기 | 하지 않음 | jOOQ로 담당 |
| 실패 item 기록 | 하지 않음 | 담당 |
| 공고 검색·추천 API | 하지 않음 | 담당 |

Airflow는 **수집 순서를 관리하는 오케스트레이터**다. Backend는 **원본을 Mate가 이해하는 데이터로 바꾸는 도메인 소유자**다.

Airflow가 DB에 직접 쓰지 않고 backend API를 거치는 이유는 다음과 같다.

- 스키마 변경 책임이 backend에 남는다.
- 공고번호, 업종코드, 지역명 매칭 규칙이 한곳에 모인다.
- 같은 원본을 정기 수집·백필·수동 복구에서 동일하게 처리할 수 있다.
- API 단위 테스트와 DB 통합 테스트를 backend에서 수행할 수 있다.

## 3. 수집하는 나라장터 API

나라장터 수집에서 사용하는 주요 operation과 책임은 다음과 같다.

| 데이터 | 나라장터 operation | 무엇을 얻는가 | 책임 경계 |
|---|---|---|---|
| 공사 공고 목록 | `getBidPblancListInfoCnstwk` | 공고번호, 공고명, 기관, 기간, 금액 등 | Airflow 수집, Backend 원문 보존·정규화 |
| 면허제한 | `getBidPblancListInfoLicenseLimit` | 제한그룹, 제한순번, 요구 업종/면허, 허용업종 | Airflow 수집, Backend 원문 보존·정규화 |
| 참가가능지역 | `getBidPblancListInfoPrtcptPsblRgn` | 공고별 참가가능지역명 | Airflow 수집, Backend 원문 보존·지역 매핑 |
| 업종·근거법규 | `getIndstrytyBaseLawrgltInfoList` | 업종코드, 업종명, 분류, 근거법규 | Airflow 수집, Backend 원문 보존·정규화 |
| 기초금액 | 관련 입찰공고정보 operation | 기초금액과 예정가격 관련 값 | Airflow window·재확인, Backend 원문 보존·정규화 |
| 물품·용역 공고 | 업무별 목록 operation | 물품·용역 공고 기본 정보 | 업무별 operation으로 수집하고 공통 원문 계약으로 전달 |

공고 목록 API는 공사·물품·용역이 나뉘지만, 면허제한과 참가가능지역 같은 보강 API는 기간 조회 시 여러 업무 종류가 섞여 올 수 있다.

### Backend 내부 API

Airflow가 직접 호출하는 주요 backend API는 다음과 같다.

| 목적 | Endpoint |
|---|---|
| Collection Run 생성 | `POST /internal/v1/nara/collection-runs` |
| 공고 목록 원본 전달 | `POST /internal/v1/nara/source-payloads` |
| 면허제한 원본 전달 | `POST /internal/v1/nara/bid-notice-license-limits/source-payloads/ingest` |
| 참가가능지역 원본 전달 | `POST /internal/v1/nara/bid-notice-participation-regions/source-payloads` |
| 작업 완료 선언 | `POST /internal/v1/nara/collection-runs/{runId}/operations/{operation}/complete` |

원본 전달 요청은 대략 다음 모양이다.

```json
{
  "source": "NARA",
  "operation": "getBidPblancListInfoLicenseLimit",
  "collectionMode": "INCREMENTAL",
  "requestKey": "NARA:LICENSE_LIMIT:INCREMENTAL:202607111000:202607111029:1",
  "requestParams": {
    "inqryDiv": "1",
    "inqryBgnDt": "202607111000",
    "inqryEndDt": "202607111029",
    "pageNo": 1,
    "numOfRows": 100
  },
  "payloadJson": {"response": {"header": {}, "body": {}}},
  "fetchedAt": "2026-07-11T10:30:03+09:00",
  "collectionRunId": 101,
  "collectionOperation": "LICENSE_LIMIT",
  "requestScope": "WINDOW"
}
```

`serviceKey`는 비밀값이므로 나라장터 호출에만 쓰고 backend의 `request_params`에는 저장하지 않는다.

## 4. 전체 정상 흐름

예를 들어 Airflow가 `2026-07-11 10:00~10:29` 구간을 담당한다고 하자.

```mermaid
sequenceDiagram
    participant A as Airflow
    participant N as 나라장터
    participant B as Backend
    participant DB as PostgreSQL

    A->>B: Collection Run 생성
    B->>DB: run과 operation 저장

    A->>N: 공고 목록 window 조회
    N-->>A: page별 원본 JSON
    A->>B: 공고 목록 source payload 전달
    B->>DB: 원본 JSON 멱등 저장
    B->>DB: bid_notices 정규화
    B->>DB: run-notice 연결 저장
    A->>B: BID_NOTICE_LIST complete

    A->>N: 면허제한 window 조회
    N-->>A: page별 원본 JSON
    A->>B: 면허제한 source payload 전달
    B->>DB: 원본 + 제한그룹/요건/업종 저장
    A->>B: LICENSE_LIMIT complete
    B->>DB: HAS_ROWS/NO_ROWS/FETCH_FAILED 확정

    A->>N: 참가가능지역 window 조회
    N-->>A: page별 원본 JSON
    A->>B: 참가가능지역 source payload 전달
    B->>DB: 원본 + 공고-지역 연결 저장
    A->>B: PARTICIPATION_REGION complete
    B->>DB: HAS_ROWS/NO_ROWS/FETCH_FAILED 확정

    B->>DB: 모든 operation 완료 후 run COMPLETED
```

### 사용자 공개 준비 조건

공고 목록 정리가 끝나 `bid_notices`에 저장돼도 일반 사용자에게 곧바로 공개하지 않는다. 서버는 공고 업무 유형에 따라 다음 필수 수집을 실제로 한 번씩 시도했는지 모두 확인한 뒤 사용자 공개 기록을 한 번만 만든다.

| 공고 업무 유형 | 공개 전에 실제 시도가 필요한 작업 |
|---|---|
| 공사 | 면허제한, 참가가능지역, 기초금액 |
| 물품·용역 | 면허제한, 참가가능지역, 기초금액, 구매품목 |

시도 완료와 성공은 구분한다.

- 데이터 있음, 정상 0건, 실제 외부 요청 실패, 실제 원문 처리 실패·부분 실패, 공고별 결과 미확정은 그 공고의 시도가 끝났다는 기록이 있으면 시도 완료다.
- 공고별 수집 요청만 만들었거나 원문을 받거나 처리하는 중인 경우, 재시도 대기, 선행 실패로 시작하지 못한 후속 작업, 실제 기록이 없는 중단은 시도 완료가 아니다.
- 수집 작업 전체가 실패했다는 사실만으로 모든 공고를 시도했다고 추측하지 않는다. 공고별 수집 요청, 실패 기록, 원문 처리 완료 기록처럼 해당 공고를 실제로 처리했다는 근거가 필요하다.

공고별 최초 시도는 기존 상세 수집 이력을 대체하지 않는 별도 확인 항목에 기록한다. 마지막 필수 항목이 채워질 때 공개 기록도 같은 작업 안에서 만들고, 공개 시각은 각 항목의 최초 시각 중 가장 늦은 값으로 정한다. 재실행과 후속 실패는 최초 시도나 공개 시각을 덮어쓰지 않는다.

이 경계 때문에 관리자는 준비 중인 공고를 계속 볼 수 있지만 일반 사용자 조회, 알림, 추천과 맞춤 이메일은 공개가 확정된 공고만 사용한다.

## 5. Collection Run이 필요한 이유

`collection run`은 Airflow가 맡은 한 번의 시간 범위 수집 묶음이다.

```text
run #101
window: 2026-07-11 10:00 ~ 10:29
mode: INCREMENTAL
```

### `nara_collection_runs`

한 번의 실행 전체를 저장한다.

| 주요 값 | 예 | 의미 |
|---|---|---|
| `collection_run_key` | `NARA:ENRICHMENT:INCREMENTAL:202607111000:202607111029` | 같은 실행 중복 생성 방지 |
| `collection_mode` | `INCREMENTAL` | 정기 수집·백필·수동 복구 구분 |
| `window_start/end` | `10:00~10:29` | 이 run이 담당한 시간 범위 |
| `status` | `RUNNING`, `COMPLETED` | 실행 전체 상태 |

### `nara_collection_run_operations`

한 run 안의 작업별 진행 상태를 저장한다.

```text
run #101
├─ BID_NOTICE_LIST
├─ LICENSE_LIMIT
└─ PARTICIPATION_REGION
```

왜 별도 테이블인가?

- 목록은 끝났지만 면허제한은 아직일 수 있다.
- 면허제한은 성공하고 참가가능지역은 실패할 수 있다.
- 어떤 작업의 모든 페이지가 끝났는지 알아야 `NO_ROWS`를 확정할 수 있다.

주요 count:

| 컬럼 | 의미 |
|---|---|
| `total_count` | 이번 operation의 기준 공고 수 |
| `fetched_count` | 보강 row가 확인된 공고 수 |
| `source_payload_count` | 저장한 원본 페이지 수 |

### `nara_collection_run_notices`

이번 run에서 실제로 발견한 공고 목록이다.

```text
run #101 -> 공고 A
run #101 -> 공고 B
run #101 -> 공고 C
```

이 테이블은 두 가지 중요한 일을 한다.

1. 보강 API 응답 중 **이번 run 대상 공고만** 고른다.
2. 보강 API에 row가 없었던 공고를 찾아 `NO_ROWS`로 만든다.

## 6. Source Payload: 원본을 먼저 보존한다

나라장터 API 한 페이지 응답을 source payload 한 행으로 저장한다.

```json
{
  "response": {
    "header": {"resultCode": "00", "resultMsg": "정상"},
    "body": {
      "totalCount": 3,
      "pageNo": 1,
      "numOfRows": 999,
      "items": {
        "item": [
          {"bidNtceNo": "A", "bidNtceOrd": "000"},
          {"bidNtceNo": "B", "bidNtceOrd": "000"},
          {"bidNtceNo": "C", "bidNtceOrd": "000"}
        ]
      }
    }
  }
}
```

공통으로 보존하는 값은 다음과 같다.

| 값 | 역할 |
|---|---|
| `source` | `NARA` 같은 원천 |
| `operation` | 어떤 API 응답인지 |
| `request_key` | 같은 호출 결과의 중복 저장 방지 |
| `request_params` | window, pageNo, numOfRows 등 호출 조건 |
| `payload_json` | 나라장터 원본 전체 |
| `fetched_at` | 외부 API 수신 시각 |
| `item_count` | 원본 item 수 |
| `status` | 정규화 처리 상태 |
| `collection_run_id` | 어느 run에서 수집했는지 |

원본을 별도로 저장하는 이유:

- parser가 바뀌면 같은 원본을 다시 처리할 수 있다.
- 나라장터 데이터와 Mate 저장 결과가 다른 이유를 추적할 수 있다.
- 일부 item 실패 시 정상 item과 실패 item을 재현할 수 있다.
- 운영자가 수집 시점과 요청 조건을 확인할 수 있다.

## 7. 멱등성: 재시도해도 중복되지 않는다

Airflow는 네트워크 오류 때문에 같은 페이지를 다시 보낼 수 있다. 그래서 요청 조건으로 안정적인 `requestKey`를 만든다.

```text
원천 + operation + collection mode + window + page
-> requestKey
```

Backend는 `request_key` unique 제약과 `ON CONFLICT`를 사용한다.

```text
첫 요청  -> 새 payload 저장, duplicate=false
재요청   -> 기존 payload 반환, duplicate=true
```

정규화 테이블에도 공고번호·차수, 그룹번호·순번, 공고·지역 등의 unique 기준을 둬서 재처리 시 row가 계속 늘지 않게 한다.

## 8. 공고 목록: 원본에서 `bid_notices`까지

공고 목록 item 예:

```json
{
  "bidNtceNo": "R25BK00932003",
  "bidNtceOrd": "000",
  "bidNtceNm": "청사 환경개선공사",
  "bidBeginDt": "2026-07-11 10:00:00",
  "bidClseDt": "2026-07-18 10:00:00",
  "ntceInsttNm": "광주광역시청",
  "dminsttNm": "광주광역시청",
  "asignBdgtAmt": 88000000,
  "presmptPrce": 80000000
}
```

### `bid_notice_source_payloads`

페이지 원본과 처리 상태를 저장한다. 일반 공고 payload는 처리 선점과 재시도를 위해 `PROCESSING`, `RETRY_WAIT`, processing token, attempt count를 가진다.

### `bid_notices`

사용자 조회와 추천의 중심이 되는 공고 기본 정보다.

```text
bid_ntce_no       = R25BK00932003
bid_ntce_ord      = 000
notice_name       = 청사 환경개선공사
bid_type          = CONSTRUCTION
bid_end_date      = 2026-07-18 10:00
order_agency_name = 광주광역시청
budget_amount     = 88,000,000
estimated_price   = 80,000,000
```

공고번호와 공고차수를 함께 unique key로 사용한다. 같은 공고가 다시 수집되면 새 row를 계속 만들지 않고 갱신한다.

### `bid_notice_source_payload_failures`

페이지 안의 특정 공고를 처리하지 못했을 때 저장한다.

```text
source_payload_id = 501
item_index        = 7
source_item_key   = R25BK00932003:000
error_code        = INVALID_DATE_TIME
error_field       = bidClseDt
raw_item_json     = 실패한 item 원본
resolution_status = OPEN
```

## 9. 면허제한: 조건식과 검색 색인을 함께 만든다

면허제한 응답 item 예:

```json
{
  "bidNtceNo": "A",
  "bidNtceOrd": "000",
  "lmtGrpNo": 1,
  "lmtSno": 1,
  "lcnsLmtNm": "전기공사업/0037",
  "permsnIndstrytyList": "[정보통신공사업/0036]",
  "indstrytyMfrcFldList": "[1^토공사]",
  "bsnsDivNm": "공사"
}
```

이 한 줄을 단순히 `공고 A -> 전기공사업`으로만 저장하면 원래 조건 관계를 잃는다. 그래서 조건 구조와 빠른 검색 색인을 분리한다.

### `bid_notice_license_limit_source_payloads`

면허제한 API 페이지 원본과 성공·실패 count를 저장한다.

### `bid_notice_license_limit_groups`

공고의 제한그룹을 저장한다. 서로 다른 그룹은 현재 확인한 계약에서 `OR`다.

```text
공고 A
├─ 그룹 1
└─ 그룹 2

의미: 그룹 1 또는 그룹 2를 만족
```

### `bid_notice_license_limit_requirements`

같은 그룹 안의 제한순번을 저장한다. 같은 그룹의 순번은 `AND`다.

```text
그룹 1
├─ 순번 1: 전기공사업
└─ 순번 2: 정보통신공사업

의미: 전기공사업 AND 정보통신공사업
```

원문 이름·파싱 이름·코드·매핑 상태를 함께 저장한다. 업종 매칭에 실패해도 원문 조건은 잃지 않는다.

### `bid_notice_license_limit_allowed_industries`

한 요구조건을 대신 만족할 수 있는 허용업종 후보를 저장한다. 같은 요구조건 안에서는 `OR` 후보로 본다.

```text
요구: 전기공사업
허용 후보: 정보통신공사업 OR 다른 공식 허용업종
```

### `bid_notice_industries`

목록 필터와 1차 추천을 빠르게 하기 위한 공고-업종 색인이다.

정확한 법적 조건식은 그룹/요건 테이블에 있고, `bid_notice_industries`는 후보를 빠르게 줄이는 용도다. 이 색인만 보고 최종 참가 가능을 확정하지 않는다.

### `bid_notice_license_limit_failures`

어느 공고의 어느 원본 row가 실패했는지 저장한다.

```text
raw_bid_ntce_no  = A
raw_bid_ntce_ord = 000
error_code       = INDUSTRY_NOT_FOUND
raw_item_json    = 원본 row
resolution_status = OPEN
```

## 10. 참가가능지역: 원문 이름과 현재 지역을 분리한다

참가가능지역 응답 item 예:

```json
{
  "bidNtceNo": "A",
  "bidNtceOrd": "000",
  "lmtSno": 1,
  "prtcptPsblRgnNm": "전라북도 익산시",
  "rgstDt": "2025-07-01 06:23:47",
  "bsnsDivNm": "공사"
}
```

나라장터는 여기에서 안정적인 지역 코드를 주지 않고 지역명 문자열을 준다. 따라서 원문을 현재 지역명으로 덮어쓰지 않는다.

### `bid_notice_participation_region_source_payloads`

참가가능지역 원본 페이지, request scope, collection run, 처리 count를 저장한다.

### `regions`

현재 지역과 과거·폐지 지역을 모두 보관하는 지역 마스터다.

```text
45140 / 전라북도 익산시       / active=false
52140 / 전북특별자치도 익산시 / active=true
```

`is_active`는 현재 필터에 노출할지 결정한다. 과거 지역도 과거 공고 원문과 정확히 연결하기 위해 삭제하지 않는다.

### `region_names`

한 지역의 공식 이름과 실제로 다른 별칭을 찾기 위한 이름 색인이다. 동일 `region_id + normalized_name`은 한 행만 둔다.

### `bid_notice_participation_regions`

공고와 참가가능지역을 연결한다.

```text
bid_notice_id         = 공고 A
raw_region_name       = 전라북도 익산시
normalized_region_name = 전라북도 익산시
region_id             = 45140에 해당하는 내부 id
mapping_status        = MATCHED_EXACT
limit_sequence_no     = 1
```

공식 과거 이름이 DB에 있으면 과거 region에 exact match한다. 저장할 때 현재 이름으로 바꾸지 않는다. 사용자가 현재 지역을 선택할 때 검색 범위를 과거 지역까지 넓힌다.

매칭하지 못해도 원문은 보존한다.

```text
raw_region_name = 공고서 참조
region_id = null
mapping_status = UNMATCHED
```

### `region_search_mappings`

현재 지역을 선택했을 때 함께 검색할 과거·관련 지역을 정의한다.

```text
검색 지역: 전북특별자치도 익산시
추가 대상: 전라북도 익산시
```

공식 변경 근거가 충분하지 않은 후보는 바로 적용하지 않고 검수 상태와 근거를 함께 관리한다.

### `bid_notice_participation_region_failures`

공고번호, 차수, 원본 지역명, 실패 코드, 원본 item을 저장한다. 공고번호가 원본부터 없다면 `item_index`와 `raw_item_json`으로 추적한다.

## 11. 업종 마스터: 공고 조건을 연결하는 기준 좌표

업종 마스터는 공고 수집 run과 별도로 정기 snapshot으로 관리한다.

### `industry_source_payloads`

`getIndstrytyBaseLawrgltInfoList` 페이지 원본과 처리 결과를 저장한다.

### `industries`

나라장터 공식 업종코드, 업종명, 분류, 근거법규와 활성 여부를 저장한다.

```text
code                = 0037
name                = 전기공사업
classification_name = 공사업
base_law_name       = 전기공사업법
is_active           = true
```

공고 면허제한의 `0037`과 회사가 보유한 `0037`을 같은 업종으로 연결할 수 있는 기준점이다.

### `industry_categories`, `industry_category_mappings`

2,900여 개 업종을 화면에서 찾기 쉽게 Mate 대분류로 묶는다. 공식 법적 분류를 대체하는 것이 아니라 UX용 분류다.

한 업종이 여러 대분류에 나타날 수 있으므로 매핑 테이블을 사용하며 primary/secondary를 강제하지 않는다.

## 12. 통합 보강 API에서 다른 공고가 섞일 때

이번 run의 공사 공고가 A, B, C라고 해보자.

```text
run 공고: A, B, C
참가가능지역 API: A, B, D(물품), E(용역)
```

Backend는 `bsnsDivNm=공사`로 고정 필터링하지 않는다. `nara_collection_run_notices`에 공고번호·차수가 있는지를 본다.

| 응답 | 처리 |
|---|---|
| A, B | 이번 run 대상이므로 정규화 |
| D, E | 원본에는 보존하지만 도메인/failure row는 만들지 않음 |
| C | operation complete 후 row 없음으로 확정 |

이 기준은 물품·용역 수집이 추가돼도 그대로 쓸 수 있다. 그 공고들이 같은 run에 포함되면 자동으로 처리 대상이 된다.

## 13. `Operation Complete`와 공고별 보강 상태

Source payload 저장은 **한 페이지를 받았다**는 뜻이다. Operation complete는 **이 API의 모든 페이지를 끝까지 수집했다**는 선언이다.

예:

```text
run 공고: A, B, C
면허제한 응답: A, C
```

모든 페이지가 끝났다는 선언 전에는 B가 아직 뒤 페이지에 있을 수 있다. Complete 이후에만 다음처럼 확정한다.

### `bid_notice_enrichment_statuses`

| 공고 | 상태 | 의미 |
|---|---|---|
| A | `HAS_ROWS` | 정상 면허제한 row가 하나 이상 있음 |
| B | `NO_ROWS` | API를 끝까지 조회했지만 B의 row가 없음 |
| C | `FETCH_FAILED` | C의 대상 row를 정상 처리하지 못함 |

`NO_ROWS`는 법적 의미를 과장하지 않는다. 정확히는 **이번 run의 해당 operation을 정상 완료했지만 원천 API에 row가 없었다**는 뜻이다.

이 테이블이 필요한 이유:

- 원본 JSON을 매번 다시 읽지 않고 현재 상태를 조회한다.
- 아직 수집 안 함과 정상 0건을 구분한다.
- 실패 공고만 재처리 대상으로 고를 수 있다.
- 상세 화면에서 데이터 없음과 장애를 구분한다.

한 공고에 정상 row와 실패 row가 함께 있으면 정상 row는 보존하고 payload/operation에는 부분 실패가 남을 수 있다. 정상 row가 하나도 없고 대상 실패만 있으면 공고 상태를 `FETCH_FAILED`로 판단한다.

## 14. 성공, 부분 성공, 전체 실패

개념적인 source payload 상태 흐름은 다음과 같다.

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: 원본 저장
    RECEIVED --> PROCESSING: 정규화 시작
    PROCESSING --> PROCESSED: 전체 성공
    PROCESSING --> PARTIALLY_PROCESSED: 일부 item 실패
    PROCESSING --> RETRY_WAIT: 재시도 가능한 시스템 오류
    PROCESSING --> FAILED: 치명 오류 또는 재시도 소진
    RETRY_WAIT --> PROCESSING: 재시도
```

모든 source payload 테이블이 현재 이 상태를 전부 갖는 것은 아니다.

| Payload 종류 | 현재 처리 시작 방식 | 현재 주요 상태 |
|---|---|---|
| 공고 목록 | 저장 commit 후 내부 이벤트·dispatcher | `RECEIVED`, `PROCESSING`, `RETRY_WAIT`, `PROCESSED`, `PARTIALLY_PROCESSED`, `FAILED` |
| 면허제한 | ingest 요청 안에서 즉시 정규화 | `RECEIVED`, `PROCESSED`, `PARTIALLY_PROCESSED`, `FAILED` |
| 참가가능지역 | 저장 commit 후 내부 이벤트·dispatcher | `RECEIVED`, `PROCESSED`, `PARTIALLY_PROCESSED`, `FAILED` |
| 업종 마스터 | ingest 요청 안에서 저장·정규화 | `RECEIVED`, `PROCESSED`, `FAILED` |

상태 집합이 조금 달라도 의미는 통일한다. `PARTIALLY_PROCESSED`는 정상 item은 반영했고 일부 item만 실패했다는 뜻이다.

### item 단위 데이터 오류

한 페이지 100건 중 99건은 정상이고 1건의 공고번호가 누락됐다고 해보자.

```text
정상 99건 -> 도메인 테이블 저장
오류 1건  -> failure 테이블 저장
payload   -> PARTIALLY_PROCESSED
```

정상 데이터를 함께 버리지 않는 이유는 수집률을 유지하기 위해서다.

### 페이지 전체 오류

```text
response/body 구조가 없음
나라장터 resultCode가 오류
DB transaction 실패
처리 불가능한 코드 오류
```

item으로 나눠 처리할 수 없으면 payload 전체를 `FAILED`로 둔다. 오류 메시지와 원본은 source payload에 남긴다.

### 상태의 층위

서로 다른 상태를 섞지 않는다.

| 층위 | 질문 | 예 |
|---|---|---|
| Source Payload | 이 원본 페이지를 처리했는가? | `PROCESSED`, `PARTIALLY_PROCESSED`, `FAILED` |
| Operation | 이 API 작업 전체가 끝났는가? | `PENDING`, `COMPLETED`, `PARTIALLY_FAILED` |
| Enrichment | 이 공고의 보강 결과는 무엇인가? | `HAS_ROWS`, `NO_ROWS`, `FETCH_FAILED` |
| Collection Run | 이번 시간 범위 실행 전체가 끝났는가? | `RUNNING`, `COMPLETED`, `PARTIALLY_FAILED` |

## 15. 재시도와 복구

### 외부 API 재시도

네트워크 오류, timeout, 나라장터 일시 오류는 Airflow task retry가 담당한다. 같은 페이지를 다시 전달해도 `requestKey`로 중복 저장하지 않는다.

### Backend 정규화 재시도

- 일반 공고 payload는 processing token, attempt count, `RETRY_WAIT`, `next_retry_at`으로 stale worker와 재시도를 관리한다.
- 면허제한은 현재 ingest 요청에서 원본 저장과 정규화를 함께 수행한다.
- 참가가능지역은 원본 commit 후 내부 이벤트로 비동기 정규화를 시작한다.
- 참가가능지역이 `RECEIVED`에 오래 머무르면 저장된 원문과 공통 Job을 기준으로 재처리하는 복구 대상이다.

### 백필과 수동 복구

`collection_mode`로 정기 수집, 과거 재수집, 수동 복구를 구분한다.

```text
INCREMENTAL  -> 정기 30분 수집
BACKFILL     -> 과거 기간 재수집
MANUAL_REPAIR -> 운영자 또는 복구 흐름
```

원본과 request params가 남아 있으므로 같은 parser로 다시 처리하거나, 특정 공고 단건 API를 호출해 복구할 수 있다.

## 16. 공고가 0건인 정상 실행

새벽처럼 신규 공고가 없는 30분 구간도 정상 실행이다. 다만 목록 처리 실패와 구분해야 한다.

### 공고 목록

다음 조건을 모두 만족할 때만 0건 완료한다.

```text
BID_NOTICE_LIST source payload 존재
모든 목록 payload가 PROCESSED
item_count 합계 = 0
run notice 수 = 0
```

### 보강 작업

목록이 정상적으로 0건이면 보강 대상이 없으므로 외부 면허제한·참가가능지역 API를 생략할 수 있다. Airflow는 각 operation complete API는 명시적으로 호출한다.

```text
BID_NOTICE_LIST complete
LICENSE_LIMIT complete(0건)
PARTICIPATION_REGION complete(0건)
-> run COMPLETED
```

Backend가 목록 완료 시 나머지 operation을 몰래 완료하지 않는다. 각 작업의 상태 전이를 Airflow와 operation 테이블에서 확인할 수 있게 한다.

목록 0건은 실패가 아니며, 각 operation이 0건 완료를 명시적으로 기록해야 한다.

## 17. 공고 하나가 저장되는 실제 예

이번 run에 A, B, C가 수집됐다고 하자.

```text
nara_collection_runs
101 / 10:00~10:29 / RUNNING

nara_collection_run_notices
101 / A
101 / B
101 / C
```

면허제한 응답:

```text
A / 그룹1 / 순번1 / 전기공사업 0037
C / 그룹1 / 순번1 / 정보통신공사업 0036
D / 물품 공고 / 가스 관련 업종
```

저장 결과:

```text
license source payload
-> A, C, D가 포함된 원본 JSON 전체

license groups/requirements
-> A의 전기공사업 조건
-> C의 정보통신공사업 조건
-> D는 run 밖이므로 저장하지 않음

bid_notice_industries
-> A - 0037
-> C - 0036

operation complete
-> A HAS_ROWS
-> B NO_ROWS
-> C HAS_ROWS
```

참가가능지역 응답:

```text
A / 전라북도 익산시
C / 경기도 수원시
E / 용역 공고 / 부산광역시
```

저장 결과:

```text
participation source payload
-> A, C, E 원본 JSON 전체

bid_notice_participation_regions
-> A - 과거 region "전라북도 익산시" - MATCHED_EXACT
-> C - region "경기도 수원시" - MATCHED_EXACT
-> E는 run 밖이므로 저장하지 않음

operation complete
-> A HAS_ROWS
-> B NO_ROWS
-> C HAS_ROWS
```

이후 사용자가 `전북특별자치도 익산시`를 선택하면 승인된 지역 검색 매핑을 통해 과거 `전라북도 익산시` 공고까지 검색 범위를 넓힐 수 있다.

## 18. 주요 테이블 관계

```mermaid
erDiagram
    NARA_COLLECTION_RUNS ||--o{ NARA_COLLECTION_RUN_OPERATIONS : has
    NARA_COLLECTION_RUNS ||--o{ NARA_COLLECTION_RUN_NOTICES : finds
    BID_NOTICES ||--o{ NARA_COLLECTION_RUN_NOTICES : belongs_to_run

    BID_NOTICE_SOURCE_PAYLOADS ||--o{ BID_NOTICE_SOURCE_PAYLOAD_FAILURES : records
    BID_NOTICE_SOURCE_PAYLOADS ||--o{ BID_NOTICES : normalizes

    BID_NOTICES ||--o{ BID_NOTICE_LICENSE_LIMIT_GROUPS : has
    BID_NOTICE_LICENSE_LIMIT_GROUPS ||--o{ BID_NOTICE_LICENSE_LIMIT_REQUIREMENTS : contains
    BID_NOTICE_LICENSE_LIMIT_REQUIREMENTS ||--o{ BID_NOTICE_LICENSE_LIMIT_ALLOWED_INDUSTRIES : allows
    BID_NOTICES ||--o{ BID_NOTICE_INDUSTRIES : indexed_by

    BID_NOTICES ||--o{ BID_NOTICE_PARTICIPATION_REGIONS : limited_to
    REGIONS ||--o{ BID_NOTICE_PARTICIPATION_REGIONS : matches

    BID_NOTICES ||--o{ BID_NOTICE_ENRICHMENT_STATUSES : tracks
```

## 19. 관련 문서

- [공고 도메인](../../domain/bid-notice.md)
- [공고 추천 도메인과 데이터 적재 흐름](../../domain/bid-notice-recommendation-flow.md)
- [업종 마스터 도메인](../../domain/industry-master.md)
- [공고 면허제한 도메인](../../domain/bid-notice-license-limit.md)
- [참가가능지역과 지역 이력 도메인](../../domain/participation-region.md)
- [Airflow 데이터 파이프라인](../../architecture/data-pipeline-airflow.md)
- [Source Payload 정책](../../architecture/source-payload-policy.md)
- [ADR-0005 Window 기반 보강 수집과 Collection Run](../../decisions/ADR-0005-window-collection-run-pattern.md)

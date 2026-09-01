# 참가가능지역과 지역 이력 도메인

> 이 문서는 Mate가 나라장터 참가가능지역을 어떻게 이해하고, 현재 행정구역과 과거 행정구역을 어떻게 연결해서 검색/추천에 사용할지 정리한 기준 문서다.

## Agent Quick Route

- 참가가능지역이 무엇인지 볼 때: `핵심 개념`, `핵심 용어`만 읽는다.
- 과거 지역명 보정이 왜 필요한지 볼 때: `문제의 본질`, `나라장터와 공공 API에서 확인한 사실`만 읽는다.
- 테이블 설계를 볼 때: `Mate의 권장 모델`, `테이블 역할`만 읽는다.
- 검색/추천 로직을 볼 때: `목록 검색과 추천은 다르게 본다`, `데이터 흐름 예시`만 읽는다.
- 구현 범위를 잡을 때: `오늘 끝낼 수 있는 범위`, `후순위 고도화`만 읽는다.

## 1. 한 줄 설명

참가가능지역은 "어느 지역 업체가 이 공고에 참여할 수 있는가"를 뜻한다.

Mate는 나라장터 원문 지역명을 그대로 보존하면서, 현재 지역 필터와 과거 공고의 과거 지역명을 연결하기 위해 지역 마스터, 지역 이름 이력, 검색 확장 규칙을 함께 관리한다.

## 2. 왜 중요한가

시공업체가 Mate에서 가장 자연스럽게 기대하는 질문은 이거다.

```text
"우리 회사 지역에서 참여 가능한 공고만 보여줘."
```

이 말은 발주기관 소재지를 보겠다는 뜻이 아니다.

서울 기관이 낸 공고라도 전국 업체가 참여 가능할 수 있고, 전남 기관이 낸 공고라도 특정 지역 업체만 참여 가능할 수 있다.

그래서 Mate의 기본 지역 필터는 `발주지역`이 아니라 `참가가능지역`이다.

문제는 시간이 지나면서 행정구역 이름이 바뀐다는 점이다.

예:

```text
과거 공고 원문: 전라남도 고흥군
현재 필터 UI: 전남광주통합특별시
```

사용자가 현재 필터에서 `전남광주통합특별시`를 선택했을 때, 과거 `전라남도 고흥군` 공고를 보여줄 것인가?

나라장터 웹은 현재 지역 필터로 과거 지역명 공고를 일부 포함해서 보여주는 것처럼 동작한다. 반면 공공 OpenAPI는 같은 보정을 자동으로 해주지 않을 수 있다.

따라서 Mate가 나라장터 웹과 비슷한 검색 경험을 제공하려면, 단순히 현재 지역명만 저장하는 것으로 부족하다.

## 3. 핵심 용어

| 용어 | 쉬운 설명 | Mate에서의 의미 |
|---|---|---|
| 참가가능지역 | 해당 지역 업체가 입찰에 참여 가능한 지역 | 1차 지역 필터의 기본 기준 |
| 발주지역 | 공고기관/수요기관 소재지에 가까운 지역 | 기본 지역 필터가 아님 |
| 지역제한 | 참가가능지역 조건이 있는지 여부 | `row 있음`, `row 없음`, `수집 실패`를 구분해야 함 |
| 원문 지역명 | 나라장터 API가 내려준 지역명 | 절대 덮어쓰지 않고 보존 |
| 현재 지역 | 지금 UI에 보여줄 행정구역 | 활성 지역 마스터 기준 |
| 과거 지역 | 폐지되었거나 이름이 바뀐 행정구역 | 검색 확장 대상이 될 수 있음 |
| 지역 마스터 | Mate가 지역을 비교하기 위해 쓰는 기준표 | 시도/시군구 중심 |
| 지역 이름 이력 | 한 지역의 공식명, 과거명, 별칭 | `old_name`, `alias` 역할 |
| 검색 확장 규칙 | 현재 지역 선택 시 함께 검색할 과거 지역 규칙 | 과거 공고 누락 방지 |
| 확신도 | 매핑이 얼마나 믿을 만한지 | 자동 확정/검토 대상 구분 |

## 4. 나라장터와 공공 API에서 확인한 사실

### 4.1 참가가능지역 API는 지역명을 중심으로 내려준다

나라장터 참가가능지역 API에서 확인한 핵심 값은 다음과 같다.

```text
bidNtceNo       공고번호
bidNtceOrd      공고차수
lmtSno          제한순번
prtcptPsblRgnNm 참가가능지역명
rgstDt          등록일시
bsnsDivNm       업무구분명
```

현재 확인한 명세와 샘플 기준으로는 `prtcptPsblRgnCd` 같은 참가가능지역 코드가 안정적으로 보인다고 전제하기 어렵다.

따라서 Mate는 원문 지역명인 `prtcptPsblRgnNm`을 반드시 저장하고, 내부 `regions` 마스터와 이름 기반으로 매핑한다.

### 4.2 행안부 법정동코드 API는 현재 법정동코드 기준이다

공공데이터포털의 `행정안전부_행정표준코드_법정동코드`는 현재 제공 중인 법정동 코드 API다.

공식 설명 기준으로 이 API는 행정표준코드관리시스템에서 현재 제공 중인 법정동 코드를 조회한다.

응답 필드에는 다음이 있다.

| 필드 | 의미 |
|---|---|
| `region_cd` | 지역코드 |
| `sido_cd` | 시도코드 |
| `sgg_cd` | 시군구코드 |
| `umd_cd` | 읍면동코드 |
| `ri_cd` | 리코드 |
| `locatadd_nm` | 지역주소명 |
| `locathigh_cd` | 상위지역코드 |
| `locallow_nm` | 최하위지역명 |
| `adpt_de` | 생성일 |

출처:

- https://www.data.go.kr/data/15077871/openapi.do

주의할 점:

이 API만으로는 "과거 전라남도가 현재 어떤 검색 지역에 포함되어야 하는가"를 완전히 알 수 없다. 현재 코드 마스터를 만들기에는 좋지만, 과거-현재 검색 보정 정책은 별도로 필요하다.

### 4.3 법정동 전체자료 txt는 과거 이름 보존에 유리하다

법정동 전체자료 txt에는 현재 존재 코드뿐 아니라 폐지 코드도 포함될 수 있다.

이 자료는 과거 공고 원문 지역명을 매칭하는 데 유리하다.

다만 폐지 코드가 있다고 해서 자동으로 "어느 현재 지역으로 검색 확장해야 하는지"가 결정되는 것은 아니다.

예:

```text
폐지 지역 A가 있다
```

이 사실만으로는 다음을 알 수 없다.

```text
A가 B로 단순 이름 변경되었는가?
A 일부가 B로 편입되었는가?
A가 B와 C로 분리되었는가?
A와 B가 합쳐져 C가 되었는가?
```

그래서 폐지 여부와 검색 확장 규칙은 분리해야 한다.

### 4.4 code.go.kr 코드변경안내는 과거-현재 매핑 후보의 공식 근거가 된다

행정표준코드관리시스템(code.go.kr)의 `코드변경안내` 게시판에는 법정동 변경/신설 안내 첨부파일이 올라온다.

이 첨부에는 변경 전 행정기관/법정동과 변경 후 행정기관/법정동이 함께 들어 있는 경우가 있다.

예:

```text
전라남도 목포시(46110) -> 전남광주통합특별시 목포시(12110)
광주광역시 동구(29110) -> 전남광주통합특별시 동구(12200)
```

Mate는 이 자료를 다음처럼 사용한다.

```text
1. code.go.kr에서 법정동 변경안내 첨부 원본을 수집한다.
2. XLSX 첨부에서 변경 전/후 지역 코드와 지역명을 추출한다.
3. 추출 결과는 바로 확정값으로 쓰지 않고 "매핑 후보"로 둔다.
4. 운영 검수 또는 명확한 공식 근거 확인 후 검색 확장 규칙으로 승격한다.
```

현재 수집/가공 스크립트와 산출물:

- `scripts/collect_code_go_kr_lawdong_changes.py`
- `outputs/code-go-kr-lawdong-changes/processed/code_go_kr_lawdong_change_mapping_candidates.csv`

통합 seed 생성 스크립트와 산출물:

- `scripts/build_region_seed_from_public_sources.py`
- `outputs/region-reference/region_master_seed.csv`
- `outputs/region-reference/region_search_mapping_seed.csv`
- `outputs/region-reference/region_search_mapping_evidence_seed.csv`

중요한 점:

이 자료는 "현재 법정동 코드 목록"이 아니라 "변경 사건"에 가깝다.

그래서 현재 지역 마스터를 만드는 용도보다는, 과거 지역을 현재 검색 필터에 연결할 때 근거 자료로 쓰는 것이 맞다.

현재 Mate는 code.go.kr XLSX 중 변경 전/후 행정기관 열이 명확한 `A_TO_E_INSTITUTION` 추출 결과만 통합 seed에 사용한다.

보조 추출 방식인 `ROW_CODE_PAIR_FALLBACK`은 진단용이다. 일부 엑셀에서는 읍면동/행정동 코드가 섞여 잘못된 후보가 생길 수 있기 때문에 운영 seed에 바로 넣지 않는다.

추가로, 연결번호나 code.go.kr 변경안내에서 바로 잡히지 않는 오래된 폐지 시군구는 KIKmix의 하위 법정동 겹침으로 후속 지역 후보를 만든다.

예:

```text
전라남도 광양군
전라남도 동광양시
```

이 두 지역은 연결번호 자료에서 직접 확인되지 않지만, KIKmix에서 하위 법정동 이름을 비교하면 `전라남도 광양시`와 많이 겹친다.

그래서 Mate는 다음 같은 후보를 만든다.

```text
전라남도 광양시 <- 전라남도 광양군
전라남도 광양시 <- 전라남도 동광양시
```

이미 `전남광주통합특별시 광양시 <- 전라남도 광양시`가 있다면, 검색 확장 후보는 한 단계 더 이어질 수 있다.

```text
전남광주통합특별시 광양시 <- 전라남도 광양군
전남광주통합특별시 광양시 <- 전라남도 동광양시
```

이런 사슬형 후보는 `TRANSITIVE_REGION_HISTORY` 근거로 남긴다.

광주처럼 행정 지위가 바뀐 케이스는 별도 근거로 분리한다.

```text
전라남도 광주시
-> 광주직할시
-> 광주광역시
-> 전남광주통합특별시
```

이 흐름은 단순한 시군구 통합이 아니라 시도 승격/분리와 명칭 변경이 섞여 있다.

그래서 Mate는 다음 후보를 `KIKMIX_ADMIN_PROMOTION` 근거로 만든다.

```text
광주직할시 <- 전라남도 광주시
광주광역시 <- 광주직할시
전남광주통합특별시 <- 광주광역시

광주직할시 동구 <- 전라남도 광주시 동구
광주광역시 동구 <- 광주직할시 동구
전남광주통합특별시 동구 <- 광주광역시 동구
```

그리고 검색 편의를 위해 다음 같은 사슬형 후보도 함께 만든다.

```text
전남광주통합특별시 동구 <- 전라남도 광주시 동구
전남광주통합특별시 <- 전라남도 광주시
```

### 4.5 나라장터 웹과 OpenAPI는 다르게 동작할 수 있다

나라장터 웹의 상세 검색에서는 현재 참가제한지역 옵션만 보여도, 과거 공고가 검색될 수 있다.

예:

```text
현재 필터: 전남광주통합특별시
검색 결과: 과거 전라남도/광주광역시 관련 공고 포함
```

반면 공공 OpenAPI 검색 조건에서는 같은 현재 지역명을 넣었을 때 과거 지역명 공고가 자동 확장되지 않을 수 있다.

이 말은 중요하다.

```text
나라장터 웹처럼 보이는 UX를 만들려면,
우리도 검색 확장 규칙을 가져야 한다.
```

## 5. 실무 사례와 베스트 프랙티스

### 5.1 지오코딩 시스템은 현재 이름만 저장하지 않는다

OpenStreetMap/Nominatim 같은 지오코딩 시스템은 보통 현재 이름만 보지 않는다.

다음처럼 여러 이름을 함께 다룬다.

```text
현재 공식명
과거명
별칭
축약명
다국어명
주소 구성용 이름
검색용 이름
```

OSM에는 `old_name`, `alt_name` 같은 이름 태그가 있다.

참고:

- https://wiki.openstreetmap.org/wiki/Key:old_name
- https://wiki.openstreetmap.org/wiki/Key:alt_name
- https://nominatim.org/release-docs/latest/customize/Import-Styles/

Mate도 같은 사고방식이 필요하다.

`regions.name` 하나에 모든 것을 밀어 넣으면 나중에 과거명, 별칭, 검색 보정이 꼬인다.

### 5.2 검색 보정은 search-time expansion이 유리하다

Elasticsearch의 synonym 설계와 비슷하게, 과거명을 현재명으로 인덱싱 시점에 다 바꿔버리는 것보다 검색 시점에 확장하는 방식이 유연하다.

검색 시점 확장의 장점:

- 매핑 규칙을 바꿔도 원본 공고를 다시 저장할 필요가 없다.
- 과거 보정 정책이 바뀌어도 검색 결과만 달라진다.
- 원문 보존과 사용자 검색 UX를 분리할 수 있다.

참고:

- https://www.elastic.co/docs/solutions/search/full-text/search-with-synonyms

Mate에서는 이렇게 해석한다.

```text
공고 원문 지역명은 그대로 둔다.
사용자가 현재 지역을 선택하면 검색 대상 region_id 목록을 확장한다.
```

### 5.3 시간 이력은 valid_from / valid_to로 표현한다

역사 지도나 temporal database에서는 어떤 사실이 실제 세계에서 유효했던 기간을 별도로 둔다.

OpenHistoricalMap은 지역/경계/이름의 변화에 시작일과 종료일을 둔다.

참고:

- https://wiki.openstreetmap.org/wiki/OpenHistoricalMap/Tags

Mate도 지역에는 다음 개념이 필요하다.

```text
이 지역명은 언제부터 언제까지 공식적으로 쓰였는가?
이 지역 row는 현재 활성인가?
이 과거 지역은 현재 어느 지역 검색에 포함되는가?
```

다만 MVP에서 지도 경계 geometry까지 다루지는 않는다. 우리는 우선 시도/시군구 단위의 이름과 검색 확장만 다룬다.

## 6. 문제의 본질

이 문제는 단순히 "전라남도라는 문자열을 전남광주통합특별시로 바꾸자"가 아니다.

실제로는 세 가지 목적이 섞여 있다.

### 6.1 원문 표시

공고 상세에서 원문은 원문대로 보여줘야 한다.

예:

```text
나라장터 원문: 전라남도 고흥군
Mate 상세 표시: 전라남도 고흥군
```

과거 공고는 당시 원문이 중요하다. 현재 명칭으로 덮어쓰면 원본 추적과 법적 해석이 흐려진다.

### 6.2 목록 검색

사용자가 현재 지역 필터를 골랐을 때 과거 관련 공고를 놓치지 않는 것이 중요하다.

예:

```text
사용자 선택: 전남광주통합특별시
검색 포함: 전남광주통합특별시, 과거 광주광역시, 과거 전라남도
```

목록 검색은 약간 넓게 잡아도 된다.

이 단계의 목적은 "검토할 만한 공고를 놓치지 않는 것"이다.

### 6.3 추천/참가 가능 후보 판단

추천은 더 조심해야 한다.

특히 현재 진행 중인 공고를 추천할 때는 회사의 현재 주소와 공고의 현재 참가가능지역 매칭이 우선이다.

과거 검색 확장 규칙을 추천 확정 판정에 그대로 쓰면 너무 넓게 추천될 수 있다.

따라서:

```text
목록 검색: 검색 확장 규칙 사용 가능
추천 후보 판단: 현재 공고 + 현재 회사 주소 + 명확한 매칭 우선
```

## 7. Mate의 권장 모델

Mate는 다음 네 층으로 지역을 다룬다.

```mermaid
flowchart TD
    A["나라장터 원문 지역명<br/>prtcptPsblRgnNm"] --> B["공고-참가가능지역 원문 저장<br/>bid_notice_participation_regions"]
    C["현재/과거 지역 마스터<br/>regions"] --> B
    D["지역 이름 이력<br/>region_names"] --> C
    E["검색 확장 규칙<br/>region_search_mappings"] --> F["목록 검색 지역 확장"]
    B --> F
    F --> G["공고 목록/과거 검색"]
    B --> H["현재 공고 추천 후보"]
```

### 7.1 원문 보존

나라장터가 내려준 `prtcptPsblRgnNm`은 그대로 저장한다.

이 값은 `raw_region_name` 같은 이름으로 보존한다.

### 7.2 현재/과거 지역 마스터

`regions`는 현재 지역만 저장하는 테이블이 아니다.

과거 공고 원문 매칭을 위해 폐지/과거 지역도 저장할 수 있어야 한다.

다만 UI 필터에는 기본적으로 `active = true`인 현재 지역만 보여준다.

### 7.3 지역 이름 이력

한 지역에는 여러 이름이 있을 수 있다.

예:

```text
현재명: 강원특별자치도
과거명: 강원도
축약명: 강원
```

이름을 `regions`에 중복 row로만 풀면 나중에 검색과 표시가 헷갈린다.

따라서 `region_names`를 둔다.

### 7.4 검색 확장 규칙

검색 확장 규칙은 사용자가 현재 지역을 골랐을 때 실제 검색에 포함할 지역을 정한다.

예:

```text
검색 지역: 전남광주통합특별시
포함 대상: 전남광주통합특별시
포함 대상: 광주광역시
포함 대상: 전라남도
```

여기서 `include_descendants = true`이면 하위 시군구까지 자동 포함한다.

그래서 `전라남도 고흥군`, `전라남도 목포시`를 하나하나 수동 매핑하지 않아도 된다.

## 8. 테이블 역할

### 8.1 `regions`

지역 자체를 나타낸다.

```text
regions
- id
- code
- name
- level
- parent_id
- active
- valid_from
- valid_to
- source
```

예:

```text
강원특별자치도
강원도
전라북도
전북특별자치도
전라남도
광주광역시
전남광주통합특별시
```

### 8.2 `region_names`

지역의 공식명, 과거명, 별칭, 축약명을 저장한다.

```text
region_names
- id
- region_id
- name
- normalized_name
- name_type
- valid_from
- valid_to
- source
```

`name_type` 예:

| 값 | 의미 |
|---|---|
| `OFFICIAL` | 공식명 |
| `OLD_NAME` | 과거명 |
| `ALIAS` | 별칭 |
| `ABBREVIATION` | 축약명 |
| `NARA_RAW` | 나라장터 원문에서 확인한 이름 |

### 8.3 `bid_notice_participation_regions`

공고 하나에 연결된 참가가능지역 row를 저장한다.

```text
bid_notice_participation_regions
- id
- bid_notice_id
- raw_region_name
- normalized_region_name
- region_id
- mapping_status
- request_scope
- limit_sequence_no
- source_payload_id
```

`region_id`는 null일 수 있다.

이유:

```text
나라장터 원문은 받았지만,
아직 우리 지역 마스터에 매핑하지 못한 경우가 있다.
```

이때도 원문은 보여줄 수 있어야 한다.

`mapping_status` 예:

| 값 | 의미 |
|---|---|
| `MATCHED` | 지역 마스터에 명확히 매칭됨 |
| `MATCHED_BY_ALIAS` | 별칭/과거명으로 매칭됨 |
| `MATCHED_BY_NORMALIZATION` | 정규화 규칙으로 매칭됨 |
| `UNMATCHED` | 매칭 실패 |
| `NEEDS_REVIEW` | 자동 매칭은 됐지만 검토 필요 |

### 8.4 `region_search_mappings`

현재 지역 필터가 과거 어떤 지역까지 포함할지 저장한다.

```text
region_search_mappings
- id
- search_region_id
- target_region_id
- include_descendants
- mapping_type
- confidence
- source
- valid_from
- valid_to
```

예:

```text
search_region: 전남광주통합특별시
target_region: 전라남도
include_descendants: true
mapping_type: MERGED
confidence: MEDIUM
source: NARA_WEB_VERIFIED
```

`confidence` 예:

| 값 | 의미 |
|---|---|
| `HIGH` | 공식 코드/명확한 이름 변경으로 확정 가능 |
| `MEDIUM` | 나라장터 웹 동작 또는 운영 검증으로 신뢰 가능 |
| `LOW` | 후보는 있으나 자동 적용 위험 |

## 9. 목록 검색과 추천은 다르게 본다

### 9.1 목록 검색

목록 검색은 사용자가 공고를 놓치지 않게 하는 것이 중요하다.

따라서 현재 지역을 선택하면 `region_search_mappings`로 검색 대상을 확장한다.

```text
사용자 선택: 전남광주통합특별시
-> search_region_id = 전남광주통합특별시
-> target_region_id 목록 조회
-> include_descendants=true면 하위 시군구까지 포함
-> bid_notice_participation_regions.region_id IN (...)
```

### 9.2 추천 후보 판단

추천은 현재 진행 중인 공고를 중심으로 한다.

이때는 회사의 현재 주소와 공고의 현재 참가가능지역 매칭을 우선한다.

검색 확장 규칙을 그대로 추천 확정에 쓰면 너무 넓게 추천될 수 있다.

따라서 1차 추천은 다음을 우선한다.

```text
현재 진행 중 공고
AND 공고 참가가능지역이 명확히 매칭됨
AND 회사 현재 소재지와 겹침
```

매칭이 애매하면 `NEEDS_REVIEW` 또는 낮은 신뢰도 후보로 둔다.

## 10. 데이터 흐름 예시

### 10.1 공고 수집

```text
Airflow
-> 나라장터 참가가능지역 API 호출
-> backend source payload ingest
-> backend process
```

나라장터 응답:

```text
bidNtceNo: R25BK00989566
bidNtceOrd: 000
lmtSno: 1
prtcptPsblRgnNm: 전라남도 고흥군
bsnsDivNm: 공사
```

backend 저장:

```text
bid_notice_participation_regions
- raw_region_name: 전라남도 고흥군
- normalized_region_name: 전라남도 고흥군
- region_id: regions.id of 전라남도 고흥군
- mapping_status: MATCHED
- limit_sequence_no: 1
```

### 10.2 현재 지역 필터 검색

사용자가 현재 UI에서 `전남광주통합특별시`를 선택한다.

검색 확장:

```text
전남광주통합특별시
전남광주통합특별시 하위 지역
광주광역시
광주광역시 하위 지역
전라남도
전라남도 하위 지역
```

결과:

```text
과거 원문이 "전라남도 고흥군"인 공고도 검색 결과에 포함될 수 있다.
```

화면 표시:

```text
참가가능지역: 전라남도 고흥군
```

원문은 바꾸지 않는다.

## 11. 자동화와 수동 검수의 경계

### 11.1 자동 확정 가능한 케이스

단순 이름 변경이나 행정 지위 변경은 자동 확정 가능성이 높다.

예:

```text
강원도 -> 강원특별자치도
전라북도 -> 전북특별자치도
제주도 -> 제주특별자치도
```

이런 케이스는 `confidence = HIGH`로 둘 수 있다.

### 11.2 검수 후 적용해야 하는 케이스

통합, 분리, 일부 편입은 조심해야 한다.

예:

```text
광주광역시 + 전라남도 -> 전남광주통합특별시
```

이 경우 전체 전라남도를 새 지역 필터에 넣는 것이 맞는지 업무적으로 검증해야 한다.

다만 code.go.kr 변경안내 XLSX처럼 변경 전/후 지역 코드가 함께 있는 공식 자료를 확인했다면, `OFFICIAL_CHANGE_NOTICE`로 근거를 남길 수 있다.

나라장터 웹이 같은 방식으로 검색 확장한다는 사실까지 확인했다면, 추가 근거로 `NARA_WEB_VERIFIED`를 함께 남길 수 있다.

### 11.3 하면 안 되는 것

다음은 피한다.

```text
원문 지역명을 현재 지역명으로 덮어쓰기
폐지 지역을 무조건 현재 지역 하나에 자동 연결
시군구 단위 전체를 수작업으로 매핑
목록 검색용 넓은 매핑을 추천 확정 로직에 그대로 사용
```

## 12. 오늘 끝낼 수 있는 범위

오늘 완전히 끝내야 하는 것은 "전국 모든 행정구역 이력 완전 자동화"가 아니다.

오늘 끝낼 범위는 다음이다.

```text
1. 지역 도메인 모델 확정
2. 원문 보존 원칙 확정
3. 현재/과거 지역 마스터 전략 확정
4. 이름 이력/별칭 모델 확정
5. 검색 확장 규칙 모델 확정
6. 대표 seed 케이스 확정
7. backend/pipelines 구현 이슈로 쪼갤 기준 확정
```

대표 seed 후보:

```text
강원도 -> 강원특별자치도
전라북도 -> 전북특별자치도
제주도 -> 제주특별자치도
광주광역시 -> 전남광주통합특별시
전라남도 -> 전남광주통합특별시
```

각 seed에는 다음 근거를 남긴다.

```text
source
confidence
mapping_type
include_descendants 여부
검증 일자
```

`전남광주통합특별시`처럼 code.go.kr 공식 변경안내에서 변경 전/후 코드가 확인되는 케이스는 자동 추출 결과를 후보로 만들고, 검수 후 확정 규칙으로 승격한다.

현재 만들어 둔 seed 산출물:

```text
outputs/region-reference/region_master_seed.csv
outputs/region-reference/region_search_mapping_seed.csv
```

현재 산출 결과:

```text
지역 마스터 후보: 575건
검색 확장 후보: 206건
검색 확장 근거: 781건
  - 법정동 연계정보 기반: 46건
  - KIKmix 하위 법정동 겹침 기반: 71건
  - code.go.kr 변경안내 XLSX 기반: 31건
  - KIKmix 행정 지위 변경 기반: 11건
  - 사슬형 지역 이력 후보: 42건
  - 법정동 연계정보와 KIKmix 근거가 합쳐진 후보: 5건
```

이 후보들은 모두 바로 운영 적용하지 않는다.

기본값은 다음처럼 둔다.

```text
review_status = NEEDS_REVIEW
auto_apply = false
```

즉, 스크립트가 만든 결과는 "DB에 넣을 수 있는 후보 목록"이지 "운영 확정 규칙"은 아니다.

검색 확장 후보와 근거는 분리해서 관리한다.

```text
region_search_mapping_seed.csv
-> 현재 지역과 과거 지역을 연결하는 후보 본체

region_search_mapping_evidence_seed.csv
-> 그 후보가 왜 생겼는지 설명하는 근거 목록
```

이렇게 나누는 이유는 반복 수집 때문이다.

예를 들어 오늘은 code.go.kr 변경안내 XLSX만 근거로 잡혔고, 다음 달 법정동 연계정보가 갱신되어 같은 매핑의 연결번호가 추가될 수 있다.

이때 매핑 row를 새로 만들거나 덮어쓰는 대신, 같은 `mapping_key`에 evidence row를 하나 더 붙이는 구조가 안전하다.

```text
mapping_key = search_region_code + "__" + target_region_code
```

같은 매핑 후보는 같은 `mapping_key`를 가진다.

따라서 반복 실행 시 처리 원칙은 다음과 같다.

```text
새 mapping_key면 새 후보로 추가
기존 mapping_key면 근거 evidence 누적
이미 승인된 매핑은 자동으로 깨지 않음
검색에는 승인된 매핑만 사용
```

## 13. 후순위 고도화

후순위로 둔다.

```text
전국 폐지 법정동 전체 자동 current mapping
지도 경계 geometry 기반 포함/분리 계산
시군구 단위 통폐합 전수 검증
과거 모든 공고와 나라장터 웹 결과 100% 대조
관리자 UI에서 매핑 후보 승인/반려
회사 주소 이력까지 포함한 과거 시점 추천
```

## 14. 구현 참고

### 14.1 backend

backend는 다음 책임을 가진다.

```text
regions 저장/조회
region_names 저장/조회
bid_notice_participation_regions 정규화
region_search_mappings 기반 검색 확장
매핑 실패/검토 필요 상태 관리
```

### 14.2 pipelines

pipelines는 다음 책임을 가진다.

```text
법정동코드 current API 또는 전체자료 수집
법정동 연계정보/변경안내 파일 수집
지역 seed CSV 생성 또는 backend 후보/evidence 등록
나라장터 참가가능지역 API window 수집
원본 payload backend 전달
operation complete 호출
```

pipeline은 Mate application table에 직접 쓰지 않는다.

code.go.kr 변경안내 자동화는 다음 순서로 본다.

```text
1. 하루 1회 정도 code.go.kr 변경안내 게시판 확인
2. 새 법정동 변경안내가 있으면 첨부파일 다운로드
3. XLSX는 자동 파싱해서 매핑 후보 생성
4. HWP/HWPX/알 수 없는 파일은 원본 보존 후 검수 대상으로 표시
5. backend에 후보 등록
6. 운영자가 승인한 후보만 검색 확장 규칙으로 활성화
```

1차에서는 HWP/HWPX 자동 파싱을 하지 않는다. 과거 자료까지 완벽히 자동화하려고 하면 범위가 커지고, 잘못된 지역 보정이 검색/추천 품질을 해칠 수 있기 때문이다.

### 14.3 운영

운영자는 다음을 볼 수 있어야 한다.

```text
매핑 실패한 원문 지역명
자동 매칭됐지만 검토가 필요한 지역명
검색 확장 규칙 목록
규칙별 source/confidence
```

관리자 UI는 후순위일 수 있지만, 테이블은 처음부터 운영자가 설명 가능한 구조로 둔다.

## 15. 결정된 것

- 참가가능지역 원문 지역명은 반드시 보존한다.
- 지역 필터의 기본 의미는 참가가능지역이다.
- 현재 지역 UI와 과거 공고 검색 보정은 분리한다.
- 추천 후보 판단과 과거 목록 검색은 같은 로직으로 보지 않는다.
- 과거 지역 보정은 search-time expansion으로 처리한다.
- 하위 지역은 `include_descendants`로 자동 포함한다.
- 매핑에는 `source`와 `confidence`를 남긴다.
- 지역 기준 seed는 KIKmix, 법정동 연계정보, code.go.kr 변경안내 XLSX를 조합해 만든다.
- code.go.kr HWP/HWPX 자료는 1차 자동 파싱 범위에서 제외하고 원본 보존/검수 대상으로 둔다.

## 16. 아직 결정하지 않은 것

- `region_search_mappings` 후보·근거 저장을 지역 적재 계약에 포함할지 별도 운영 경로로 분리할지
- 대표 seed를 어디까지 넣을지
- 관리자 검토 UI를 언제 만들지
- 지역 count를 현재 지역 기준으로 과거 확장까지 합산할지

## 17. 관련 문서

- [공고 도메인](bid-notice.md)
- [공고 추천 도메인과 데이터 적재 흐름](bid-notice-recommendation-flow.md)
- [Airflow 데이터 파이프라인](../architecture/data-pipeline-airflow.md)
- [ADR-0005 Window 기반 보강 수집과 Collection Run 사용](../decisions/ADR-0005-window-collection-run-pattern.md)
- [Source Payload 정책](../architecture/source-payload-policy.md)

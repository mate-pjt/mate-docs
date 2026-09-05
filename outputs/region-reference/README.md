# 지역 기준 데이터 산출물

> [outputs 안내](../README.md)에서 연구 artifact와 runtime 데이터의 경계를 먼저 확인한다.

이 폴더는 Mate의 참가가능지역 필터와 과거 지역명 보정을 위해 재생성할 수 있도록 만든 지역 기준 CSV 연구 산출물을 담는다. CSV의 매핑 후보는 검수 전 운영 DB의 확정값이 아니다.

핵심은 두 가지다.

1. `region_master_seed.csv`: 현재/과거 시도, 시군구 기준 지역 마스터 후보
2. `region_search_mapping_seed.csv`: 현재 지역을 선택했을 때 함께 검색할 과거 지역 매핑 후보
3. `region_search_mapping_evidence_seed.csv`: 매핑 후보가 생긴 근거 목록

## 왜 만들었나

나라장터 참가가능지역 API는 공고의 참가가능지역명을 문자열로 내려준다.

예:

```text
전라남도 고흥군
강원도 춘천시
전라북도 익산시
```

그런데 서비스 화면에서는 현재 기준 지역을 보여줘야 한다.

예:

```text
강원특별자치도
전북특별자치도
전남광주통합특별시
```

그래서 Mate는 원문 지역명은 그대로 보존하고, 검색할 때만 현재 지역 선택을 과거 지역까지 확장한다.

예:

```text
사용자 선택: 강원특별자치도 춘천시
실제 검색 포함: 강원특별자치도 춘천시 + 과거 강원도 춘천시
```

## 입력 자료

현재 산출물은 세 자료를 합쳐 만든다.

| 자료 | 용도 |
|---|---|
| KIKmix 말소코드 포함 엑셀 | 현재/폐지 법정동 코드 기반 지역 마스터 생성 |
| 국가데이터처 법정동 연계정보 CSV | 같은 연결번호를 가진 과거/현재 지역 매핑 후보 생성 |
| code.go.kr 법정동 변경안내 XLSX 추출 결과 | 변경 전/후 코드가 명시된 공식 변경 매핑 후보 생성 |

code.go.kr 변경안내 중 HWP/HWPX/알 수 없는 바이너리 파일은 원본만 보존하고 자동 파싱하지 않는다.

KIKmix 말소코드 포함 엑셀은 지역 마스터 생성뿐 아니라 오래된 폐지 시군구의 후속 지역 후보를 찾는 데도 사용한다.

예:

```text
전라남도 광양군
-> 하위 법정동 이름이 전라남도 광양시와 많이 겹침
-> 전라남도 광양시의 과거 지역 후보로 생성
```

## 재생성 방법

```bash
python3 scripts/build_region_seed_from_public_sources.py
```

스크립트 위치:

```text
mate-docs/scripts/build_region_seed_from_public_sources.py
```

기본 실행은 `~/Downloads`에서 다음 파일을 자동으로 찾는다.

- `KIKmix.*(말소코드포함).xlsx`
- `국가데이터처_법정동 연계정보_*.csv`

code.go.kr 후보 파일은 기본적으로 아래 경로를 사용한다.

```text
outputs/code-go-kr-lawdong-changes/processed/code_go_kr_lawdong_change_mapping_candidates.csv
```

## 현재 산출 결과

```text
regions=575
linkage_mapping_candidates=51
kikmix_overlap_mapping_candidates=76
kikmix_admin_promotion_mapping_candidates=11
code_go_kr_mapping_candidates=31
merged_mapping_candidates=206
```

파일 행 수:

```text
region_master_seed.csv: 575 rows
region_search_mapping_seed.csv: 206 rows
region_search_mapping_evidence_seed.csv: 781 rows
```

## region_master_seed.csv

Mate의 지역 마스터 후보 파일이다.

현재는 화면 필터와 공고 참가가능지역 매칭에 필요한 시도/시군구까지만 만든다. 읍면동/리는 아직 포함하지 않는다.

주요 컬럼:

| 컬럼 | 의미 |
|---|---|
| `code` | 시도 2자리 또는 시군구 5자리 코드 |
| `name` | 지역명 |
| `level` | `SIDO` 또는 `SIGUNGU` |
| `parent_code` | 상위 시도 코드 |
| `active` | 현재 활성 지역인지 여부 |
| `created_at` | 생성일자 |
| `abolished_at` | 말소일자 |
| `source` | 기준 자료 출처 |

예:

```text
51,강원특별자치도,SIDO,,true,20230611,,KIKMIX
51110,강원특별자치도 춘천시,SIGUNGU,51,true,20230611,,KIKMIX
42,강원도,SIDO,,false,19880423,20230611,KIKMIX
42110,강원도 춘천시,SIGUNGU,42,false,19880423,20230611,KIKMIX
```

## region_search_mapping_seed.csv

현재 지역을 선택했을 때 같이 검색할 과거 지역 후보 파일이다.

이 파일은 곧바로 운영 DB에 확정 적용하기 위한 파일이 아니다. 기본값은 모두 `auto_apply=false`, `review_status=NEEDS_REVIEW`다.

주요 컬럼:

| 컬럼 | 의미 |
|---|---|
| `mapping_key` | `search_region_code + target_region_code`로 만든 안정적인 후보 식별자 |
| `search_region_code` | 사용자가 선택하는 현재 지역 코드 |
| `search_region_name` | 사용자가 선택하는 현재 지역명 |
| `target_region_code` | 실제 검색에 추가로 포함할 과거 지역 코드 |
| `target_region_name` | 실제 검색에 추가로 포함할 과거 지역명 |
| `include_descendants` | 하위 시군구까지 포함할지 여부 |
| `relation_type` | 이름 변경/재코딩/통합 등 관계 유형 |
| `confidence` | 근거 신뢰도 |
| `review_status` | 운영 검수 상태 |
| `auto_apply` | 자동 반영 여부 |
| `source` | 후보를 만든 근거 자료 |
| `source_detail` | 연결번호 또는 첨부파일 row 등 상세 근거 |
| `evidence_count` | 합쳐진 근거 수 |
| `note` | 생성 판단 메모 |

예:

```text
search_region_name: 강원특별자치도 춘천시
target_region_name: 강원도 춘천시
source: LINK_NUMBER
confidence: HIGH
```

```text
search_region_name: 전남광주통합특별시 고흥군
target_region_name: 전라남도 고흥군
source: CODE_GO_KR_CHANGE_NOTICE_XLSX
confidence: HIGH
```

## source별 의미

`region_search_mapping_seed.csv`의 `source`, `source_detail`, `evidence_count`는 사람이 빠르게 훑어보기 위한 요약이다.

DB나 관리자 화면에서 근거를 정확히 다룰 때는 `region_search_mapping_evidence_seed.csv`를 기준으로 본다.

### LINK_NUMBER

국가데이터처 법정동 연계정보의 `연결번호`를 이용한 후보다.

같은 연결번호 안에서 과거 코드와 현재 코드가 함께 발견되면 다음처럼 매핑 후보를 만든다.

```text
강원도 춘천시 -> 강원특별자치도 춘천시
전라북도 익산시 -> 전북특별자치도 익산시
```

다만 연결번호만으로는 복잡한 분리/통합을 완전히 설명하기 어렵다. 그래서 자동 적용하지 않고 검수 후보로 둔다.

### CODE_GO_KR_CHANGE_NOTICE_XLSX

code.go.kr 법정동 변경안내 XLSX에서 변경 전/후 코드가 직접 확인된 후보다.

현재 통합 산출물에는 `A_TO_E_INSTITUTION` 방식으로 추출한 행만 사용한다.

`ROW_CODE_PAIR_FALLBACK` 방식은 진단용으로만 본다. 일부 행에서 읍면동/행정동 코드가 섞여 잘못된 후보가 생길 수 있기 때문이다.

### KIKMIX_CHILD_OVERLAP

KIKmix 말소코드 포함 자료에서 폐지된 시군구와 후속 시군구의 하위 법정동 이름이 많이 겹칠 때 만든 후보다.

예:

```text
전라남도 광양시 <- 전라남도 광양군
전라남도 광양시 <- 전라남도 동광양시
전라남도 여수시 <- 전라남도 여천시
전라남도 순천시 <- 전라남도 승주군
```

현재 기준은 다음과 같다.

```text
하위 법정동 겹침 수 >= 5
겹침 비율 >= 50%
75% 이상이면 HIGH
50% 이상이면 MEDIUM
```

이 방식은 연결번호가 없는 오래된 행정구역 변경 후보를 찾기 위한 보조 근거다. 자동 적용하지 않고 검수 후보로 둔다.

### KIKMIX_ADMIN_PROMOTION

KIKmix 말소코드 포함 자료에서 행정 지위 변경이나 시도 승격/분리 흐름이 명확한 경우를 별도 규칙으로 만든 후보다.

예:

```text
광주광역시 <- 광주직할시
전남광주통합특별시 <- 광주광역시
광주직할시 <- 전라남도 광주시
광주직할시 동구 <- 전라남도 광주시 동구
광주직할시 광산구 <- 전라남도 광산군
```

이 케이스는 단순한 시군구 통합이 아니라 행정 지위 변경이 섞여 있으므로 `KIKMIX_CHILD_OVERLAP`과 분리해서 관리한다.

### TRANSITIVE_REGION_HISTORY

이미 만들어진 매핑 두 개를 연결해서 만든 검색 확장 후보다.

예:

```text
전남광주통합특별시 광양시 <- 전라남도 광양시
전라남도 광양시 <- 전라남도 광양군

따라서:
전남광주통합특별시 광양시 <- 전라남도 광양군
```

이 후보도 운영 확정값이 아니다. 검색 누락을 줄이기 위한 검수 후보로 본다.

## region_search_mapping_evidence_seed.csv

매핑 후보가 왜 만들어졌는지 기록한 근거 파일이다.

`region_search_mapping_seed.csv` 한 row에 여러 근거가 붙을 수 있으므로, 근거는 별도 파일로 분리한다.

예:

```text
mapping_key = 12190__46740
매핑 = 전남광주통합특별시 광양시 <- 전라남도 광양군
근거 = 전남광주통합특별시 광양시 <- 전라남도 광양시
근거 = 전라남도 광양시 <- 전라남도 광양군
```

주요 컬럼:

| 컬럼 | 의미 |
|---|---|
| `mapping_key` | 매핑 후보 식별자 |
| `evidence_no` | 한 매핑 안에서의 근거 순번 |
| `search_region_code` | 현재 검색 지역 코드 |
| `target_region_code` | 함께 검색할 과거 지역 코드 |
| `source` | 근거 출처 |
| `confidence` | 근거 신뢰도 |
| `relation_type` | 근거가 설명하는 관계 유형 |
| `detail` | 사람이 읽는 근거 요약 |
| `source_file` | 근거 파일 경로 |
| `source_row` | 근거 파일 row |
| `link_number` | 법정동 연계정보 연결번호 |
| `old_code` | 과거 코드 |
| `new_code` | 새 코드 |
| `successor_code` | KIKmix 겹침으로 찾은 후속 지역 코드 |
| `overlap_count` | 겹친 하위 법정동 수 |
| `old_child_count` | 과거 지역의 하위 법정동 수 |
| `overlap_ratio` | 하위 법정동 겹침 비율 |
| `route` | 사슬형 매핑 경로 |
| `note` | 생성 판단 메모 |

이 구조 덕분에 같은 매핑 후보에 새로운 공식 근거가 나중에 추가되어도 매핑 row를 갈아엎지 않고 evidence row만 누적할 수 있다.

## 운영 반영 흐름

권장 흐름은 다음과 같다.

```text
1. 스크립트로 seed CSV 생성
2. backend가 CSV를 후보 테이블로 import
3. 운영자 또는 개발자가 후보를 검수
4. 승인된 후보만 검색 확장 규칙으로 활성화
5. 공고 목록 검색에서 현재 지역 선택 시 과거 지역까지 확장
```

이렇게 하면 원문 데이터는 건드리지 않고, 검색 보정 정책만 안전하게 바꿀 수 있다.

## 주의점

- 과거 공고 상세 화면에는 나라장터 원문 지역명을 그대로 보여준다.
- 목록 검색에서는 과거 지역을 넓게 포함할 수 있다.
- 추천/참가 가능 판정에서는 현재 진행 중 공고와 회사의 현재 주소를 더 보수적으로 본다.
- `confidence=HIGH`여도 바로 운영 확정이라는 뜻은 아니다. `auto_apply=false`가 기본이다.
- HWP/HWPX 파일은 자동 추출 후보에 포함하지 않는다. 원본을 보존하고 후보 coverage를 해석할 때 형식별 추출 범위를 구분한다.

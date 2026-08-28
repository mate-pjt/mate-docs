# 지역 정규화 조사 근거

> 이 문서는 참가가능지역의 지역명·코드·이력을 설명할 때 재사용할 수 있는 외부 자료와 로컬 조사 산출물을 기록한다. 제품의 현재 필터 계약은 [참가가능지역 도메인](../domain/bid/participation-region.md)을 따른다.

## 조사 범위

확인하려는 질문은 세 가지다.

1. 나라장터 참가가능지역 원문은 어떤 식별값을 제공하는가?
2. 현재와 폐지된 법정동 코드·이름은 어디에서 확인할 수 있는가?
3. 과거 지역을 현재 검색 지역에 연결할 때 어떤 근거가 확정 자료이고 어떤 근거가 파생 후보인가?

이 문서는 행정구역 개편을 예측하지 않는다. 확인한 공식 자료와 이미 생성된 근거 산출물만 다룬다.

## 나라장터 참가가능지역 계약

현재 `mate-pipelines`의 공식 operation은 `getBidPblancListInfoPrtcptPsblRgn`이다.

저장·파싱 계약과 테스트에서 확인한 핵심 필드는 다음과 같다.

| 필드 | 확인된 용도 |
|---|---|
| `bidNtceNo` | 입찰공고번호 |
| `bidNtceOrd` | 공고 차수 |
| `lmtSno` | 참가가능지역 제한 순번 |
| `prtcptPsblRgnNm` | 참가가능지역 원문 이름 |
| `rgstDt` | 원천 등록 시각 |
| `bsnsDivNm` | 업무 구분 이름 |

현재 저장 계약은 `prtcptPsblRgnNm`을 기준으로 한다. 참가가능지역을 안정적으로 식별하는 별도 코드 필드는 현행 code와 fixtures에서 확인하지 못했다.

따라서 지역 코드를 원천에 있었다고 추정해 만들 수 없고, 원문 이름과 내부 매핑 근거를 함께 보존해야 한다.

## 행정안전부 법정동 코드 자료

[공공데이터포털 법정동코드 OpenAPI](https://www.data.go.kr/data/15077871/openapi.do)는 행정표준코드관리시스템에서 현재 제공 중인 법정동 코드 API라고 설명한다.

공식 응답 명세에서 확인되는 필드는 다음과 같다.

| 필드 | 의미 |
|---|---|
| `region_cd` | 10자리 지역 코드 |
| `sido_cd` | 시·도 코드 부분 |
| `sgg_cd` | 시군구 코드 부분 |
| `umd_cd` | 읍면동 코드 부분 |
| `ri_cd` | 리 코드 부분 |
| `locatadd_nm` | 전체 지역주소명 |
| `locathigh_cd` | 상위 지역 코드 |
| `locallow_nm` | 최하위 지역명 |
| `adpt_de` | 생성일 |

이 API는 현재 코드와 계층을 확인하는 일에는 적합하다. 그러나 응답 한 건만으로 폐지 지역의 후속 지역이나 분할·통합 관계까지 증명하지는 않는다.

[행정표준코드관리시스템 법정동코드 목록](https://www.code.go.kr/stdcode/regCodeL.do)은 현존·폐지 구분, 생성일, 폐지일, 상위지역코드와 법정동 전체자료를 제공한다.

폐지 코드와 과거 이름은 과거 공고 원문을 식별하는 근거가 된다. 폐지되었다는 사실 자체는 현재 어느 지역 검색에 포함해야 하는지까지 결정하지 않는다.

## 코드변경안내의 증거 성격

[행정표준코드관리시스템 코드변경안내](https://www.code.go.kr/bbsmng/dataBbsL.do)는 날짜가 명시된 코드 변경 사건과 첨부파일을 게시한다.

첨부에서 변경 전·후 기관 또는 법정동 코드가 명확히 짝지어질 때, 다음 관계의 직접 근거로 사용할 수 있다.

```text
과거 코드·이름 -> 변경 후 코드·이름
변경 효력일
근거 게시물과 첨부파일
```

로컬 수집기는 [collect_code_go_kr_lawdong_changes.py](../../scripts/collect_code_go_kr_lawdong_changes.py)이며, 추출 결과는 [code_go_kr_lawdong_change_mapping_candidates.csv](../../outputs/code-go-kr-lawdong-changes/processed/code_go_kr_lawdong_change_mapping_candidates.csv)에 남아 있다.

현재 가공에서 `A_TO_E_INSTITUTION`은 변경 전·후 행정기관 열이 명확한 경우다. `ROW_CODE_PAIR_FALLBACK`은 같은 행의 코드 쌍을 이용한 보조 추출이라 읍면동·행정동 코드가 섞일 가능성이 있고, 직접 공식 관계와 같은 강도로 볼 수 없다.

후보 CSV는 공식 첨부를 가공한 결과이지 그 자체가 새로운 공식 고시는 아니다. 원본 게시물, 첨부파일, 행 번호를 함께 추적해야 재검증할 수 있다.

## KIKmix와 연결번호 자료

로컬 지역 seed 생성은 KIKmix 말소코드 포함 자료와 법정동 연계정보를 사용한다.

KIKmix에서 보존한 값은 지역 코드, 이름, 단계, 상위 코드, 현존 여부, 생성일과 폐지일이다. 이 값들은 현재·과거 지역 마스터와 유효기간을 구성하는 자료다.

연계정보의 연결번호는 과거 코드와 현재 코드가 같은 변경 계보에 속한다는 근거가 된다. 연결번호 그룹 안에서 현재 활성 후보가 하나로 확인되는 경우 로컬 산출물은 `LINK_NUMBER` 근거로 기록한다.

예를 들어 현재 산출물에는 다음 관계가 연결번호 근거와 함께 존재한다.

| 현재 검색 지역 | 과거 대상 지역 | 근거 |
|---|---|---|
| 강원특별자치도 `51` | 강원도 `42` | 연결번호 `2159` |
| 전북특별자치도 `52` | 전라북도 `45` | 연결번호 `2857` |

같은 산출물에서 강원도는 2023-06-11 종료, 강원특별자치도는 그날 시작으로 기록되어 있다. 전라북도는 2024-01-18 종료, 전북특별자치도는 그날 시작으로 기록되어 있다.

이 예시는 현재 저장된 조사 snapshot의 내용이다. 향후 원천 갱신 때도 코드, 유효일, 연결번호가 함께 유지되는지 확인할 수 있어야 한다.

## 파생 관계의 한계

연결번호나 직접 변경 첨부가 없는 오래된 시군구에는 하위 법정동 이름 겹침으로 후속 후보를 만들 수 있다.

현재 산출물은 이를 `KIKMIX_CHILD_OVERLAP`으로 기록하고 `overlap_count`, `old_child_count`, `overlap_ratio`를 남긴다.

하위 이름 겹침은 후보를 설명하는 휴리스틱이지 공식 승계 관계를 단독으로 증명하지 않는다. 이름이 같은 하위 지역, 부분 편입, 분할 또는 경계 변경이 있을 수 있기 때문이다.

여러 단계 관계를 이어 만든 `TRANSITIVE_REGION_HISTORY`도 각 직접 관계보다 강한 새 증거가 아니다. 경로를 재현하기 위한 파생 근거다.

광역 지위 변경을 이름만으로 잇는 `KIKMIX_ADMIN_PROMOTION` 역시 직접 코드 변경 첨부 또는 별도 공식 근거와 함께 검토해야 한다.

## 통합 산출물과 provenance

[build_region_seed_from_public_sources.py](../../scripts/build_region_seed_from_public_sources.py)는 외부 자료를 다음 세 산출물로 분리한다.

- [region_master_seed.csv](../../outputs/region-reference/region_master_seed.csv): 현재·과거 지역 코드, 이름, 계층, 유효기간
- [region_search_mapping_seed.csv](../../outputs/region-reference/region_search_mapping_seed.csv): 현재 검색 지역에서 과거 target으로 향하는 후보 관계
- [region_search_mapping_evidence_seed.csv](../../outputs/region-reference/region_search_mapping_evidence_seed.csv): 관계별 출처, 코드, 연결번호, 겹침 수치와 경로

후보 mapping의 기본 상태는 `NEEDS_REVIEW`, `auto_apply=false`다. 이는 자료를 수집했다는 사실과 사용자 검색에 자동 적용해도 된다는 결정을 분리한다.

증거를 읽을 때의 강도는 다음 순서로 구분한다.

1. 변경 전·후가 명시된 공식 변경 첨부와 효력일
2. 공식 코드 자료의 연결번호와 유효기간
3. 원천에서 직접 확인한 현재·폐지 코드와 이름
4. 하위 이름 겹침, 행정 지위 추론, 전이 경로 같은 파생 후보
5. 수동 메모나 운영 관찰

아래 단계의 근거만으로 위 단계의 확정 관계를 주장하지 않는다.

## 다른 검색 시스템에서 얻는 설계 근거

[OpenStreetMap 이름 모델](https://wiki.openstreetmap.org/wiki/Key:name)은 기본 이름과 `old_name`, `alt_name` 같은 이름 변형을 구분한다. [OpenHistoricalMap 태그](https://wiki.openstreetmap.org/wiki/OpenHistoricalMap/Tags)는 역사 객체에 시작·종료 시점을 표현한다.

이는 한국 행정구역 관계를 증명하는 자료는 아니다. 다만 현재 이름 하나로 과거 이름을 덮어쓰지 않고 이름 종류와 유효기간을 별도로 보존하는 모델이 널리 쓰인다는 비교 근거다.

[Elasticsearch의 동의어 문서](https://www.elastic.co/docs/solutions/search/full-text/search-with-synonyms)는 index-time 동의어보다 search-time 동의어가 규칙 변경 시 재색인이 필요 없어 더 유연하다고 설명한다.

이 역시 특정 지역 매핑의 공식 근거가 아니다. 원문 공고를 바꾸지 않고 승인된 검색 규칙만 바꿀 수 있게 하는 search-time expansion의 운영상 근거다.

## 확인하지 못한 주장

- 나라장터 OpenAPI가 현재 지역명으로 과거 지역 공고를 자동 확장한다는 근거는 확인하지 못했다.
- 나라장터 웹 검색이 어떤 내부 과거 지역 매핑표를 사용하는지는 확인하지 못했다.
- 참가가능지역 응답의 안정적인 공식 지역 코드 필드는 현행 code와 fixtures에서 확인하지 못했다.
- KIKmix 하위 이름 겹침만으로 법적 승계나 동일 행정구역임을 확정할 수 없다.

이 주장들은 검증 전까지 자동 매핑의 근거로 사용하지 않는다.

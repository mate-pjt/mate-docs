# 지역 기준 데이터 파이프라인

## 프로젝트 개요

Mate의 지역 필터는 나라장터 참가가능지역을 기준으로 동작한다.

문제는 나라장터 공고에는 과거 지역명이 그대로 남아 있고, 사용자는 현재 지역명으로 검색한다는 점이다.

예:

```text
과거 공고 원문: 전라남도 광양군
현재 UI 필터: 전남광주통합특별시 광양시
```

따라서 Mate는 원문 지역명을 덮어쓰지 않고, 현재 지역을 선택했을 때 과거 지역까지 검색 대상을 확장하는 구조를 둔다.

## 현재 만든 산출물

초기 검증을 위해 CSV seed를 만들었다.

```text
outputs/region-reference/region_master_seed.csv
outputs/region-reference/region_search_mapping_seed.csv
outputs/region-reference/region_search_mapping_evidence_seed.csv
```

각 파일의 역할:

```text
region_master_seed.csv
-> 현재/과거 시도, 시군구 지역 마스터 후보

region_search_mapping_seed.csv
-> 현재 지역 선택 시 함께 검색할 과거 지역 매핑 후보

region_search_mapping_evidence_seed.csv
-> 매핑 후보가 생긴 근거 목록
```

현재 기준 결과:

```text
지역 마스터 후보: 575건
검색 매핑 후보: 206건
검색 매핑 근거: 781건
```

## 사용한 원천 데이터

현재 스크립트는 다음 자료를 조합한다.

```text
KIKmix 말소코드 포함 엑셀
국가데이터처 법정동 연계정보 CSV
code.go.kr 법정동 변경안내 XLSX 추출 결과
```

HWP/HWPX/알 수 없는 바이너리 첨부는 자동 파싱하지 않는다. 원본은 보존하고, 후속 검수 또는 별도 파서 대상으로 둔다.

## 매핑 후보 생성 방식

### 1. 법정동 연계정보

같은 연결번호로 묶인 과거/현재 지역을 후보로 만든다.

예:

```text
강원특별자치도 춘천시 <- 강원도 춘천시
전북특별자치도 익산시 <- 전라북도 익산시
```

### 2. code.go.kr 변경안내 XLSX

변경 전/후 코드가 엑셀에 명확히 있는 경우 후보로 만든다.

예:

```text
전남광주통합특별시 고흥군 <- 전라남도 고흥군
전남광주통합특별시 동구 <- 광주광역시 동구
```

현재 통합 seed에는 `A_TO_E_INSTITUTION` 방식으로 추출한 행만 사용한다.

### 3. KIKmix 하위 법정동 겹침

연결번호나 code.go.kr 변경안내로 직접 잡히지 않는 오래된 폐지 시군구는 하위 법정동 이름 겹침으로 후속 지역 후보를 만든다.

예:

```text
전라남도 광양시 <- 전라남도 광양군
전라남도 광양시 <- 전라남도 동광양시
전라남도 여수시 <- 전라남도 여천시
전라남도 순천시 <- 전라남도 승주군
```

현재 기준:

```text
하위 법정동 겹침 수 >= 5
겹침 비율 >= 50%
75% 이상이면 HIGH
50% 이상이면 MEDIUM
```

### 4. 광주 행정 지위 변경

광주처럼 시도 승격/명칭 변경이 섞인 케이스는 별도 근거로 둔다.

```text
전라남도 광주시
-> 광주직할시
-> 광주광역시
-> 전남광주통합특별시
```

예:

```text
전남광주통합특별시 동구 <- 전라남도 광주시 동구
전남광주통합특별시 광산구 <- 전라남도 광산군
```

### 5. 사슬형 매핑

직접 매핑 두 개 이상이 이어질 수 있으면 최종 검색 후보도 만든다.

예:

```text
전남광주통합특별시 광양시 <- 전라남도 광양시
전라남도 광양시 <- 전라남도 광양군

결과:
전남광주통합특별시 광양시 <- 전라남도 광양군
```

## DB 구현 방향

CSV는 초기 검증용이다. 운영에서는 매번 파일을 사람이 열어보는 방식이 아니라 DB 후보 테이블로 바로 등록한다.

추천 테이블:

```text
region_reference_runs
region_reference_files
regions
region_search_mappings
region_search_mapping_evidences
```

운영 흐름:

```text
Airflow가 공식 자료 확인
-> 원본 파일 저장
-> 파싱
-> backend internal API로 후보/evidence upsert
-> 운영자 검수
-> 승인된 매핑만 검색에 사용
```

중요한 원칙:

```text
새 mapping_key면 새 후보 생성
기존 mapping_key면 evidence 누적
이미 승인된 매핑은 자동으로 깨지 않음
검색에는 승인된 매핑만 사용
```

`mapping_key`는 다음처럼 만든다.

```text
search_region_code + "__" + target_region_code
```

## 운영 상태

현재 seed는 모두 후보 상태다.

```text
review_status = NEEDS_REVIEW
auto_apply = false
```

이 뜻은 다음과 같다.

```text
DB에 넣을 수 있는 후보이지만,
운영 검색에 바로 적용할 확정 규칙은 아니다.
```

운영 검색에는 승인된 매핑만 사용한다.

## 후속 구현 작업

다음 구현은 이 순서가 좋다.

```text
1. backend에 regions seed import/upsert 추가
2. region_search_mappings 후보 저장 추가
3. region_search_mapping_evidences 저장 추가
4. 승인된 매핑만 사용하는 검색 확장 쿼리 구현
5. Airflow가 CSV 대신 backend internal API로 후보/evidence 전송
6. 관리자 검수 화면 또는 최소 운영 명령 추가
```

1차에서는 관리자 UI가 없어도 된다. 대신 DB에서 검수 상태를 바꿀 수 있는 운영 명령이나 internal API는 필요하다.

## 주의점

- 공고 상세에는 나라장터 원문 지역명을 그대로 보여준다.
- 검색 확장은 목록 검색 누락 방지용이다.
- 추천/참가 가능 판정은 목록 검색보다 보수적으로 본다.
- HWP/HWPX 자동 파싱은 1차 범위가 아니다.
- 새 공식 자료가 생겨도 기존 승인 규칙을 자동 삭제하지 않는다.

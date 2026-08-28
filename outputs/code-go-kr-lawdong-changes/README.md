# code.go.kr 법정동 변경안내 수집 결과

> [outputs 안내](../README.md)에서 연구 artifact와 runtime 데이터의 경계를 먼저 확인한다.

행정표준코드관리시스템(code.go.kr)의 `코드변경안내` 게시판에서 법정동 변경/신설 안내 첨부파일을 수집하고, 가능한 범위에서 변경 전/후 행정구역 매핑 후보를 추출한 산출물이다.

원본 첨부, 추출본과 CSV는 다시 검토할 수 있는 연구 증거이며 runtime DB나 개인 학습 자료가 아니다. 자동 매핑 후보는 검수와 별도 import 계약 없이 운영 사실로 확정하지 않는다.

## 재실행 방법

```bash
python3 scripts/collect_code_go_kr_lawdong_changes.py
```

스크립트 위치:

```text
mate-docs/scripts/collect_code_go_kr_lawdong_changes.py
```

## 산출물 구조

```text
outputs/code-go-kr-lawdong-changes/
  raw_downloads/   # code.go.kr에서 받은 원본 첨부파일
  extracted/       # zip 첨부에서 꺼낸 파일 또는 단일 첨부 보존본
  processed/       # 분석용 CSV 결과
```

## 처리 결과

- 법정동 변경/신설 안내 게시글: 79건
- 추출/보존 파일: 86개
- 자동 매핑 후보: 115건
- 전체 산출물 크기: 약 7.8MB

주의할 점:

이 `115건`은 분석용 원시 후보 수다. 실제 지역 검색 seed를 만들 때는 이 중 `parser = A_TO_E_INSTITUTION`으로 추출된 행만 사용한다.

`ROW_CODE_PAIR_FALLBACK` 방식은 엑셀 안의 코드 쌍을 보조적으로 찾는 진단용이다. 일부 파일에서는 읍면동/행정동 코드가 섞여 잘못된 후보가 생길 수 있으므로, 운영 DB seed에는 바로 넣지 않는다.

## CSV 파일

### code_go_kr_lawdong_change_sources.csv

수집한 게시글 목록이다.

주요 컬럼:

- `board_no`: 게시글 번호
- `sn`: code.go.kr 내부 게시글 식별자
- `title`: 게시글 제목
- `post_date`: 게시일
- `download_url`: 첨부 다운로드 URL
- `download_file`: 저장한 원본 첨부파일 경로
- `extracted_file_count`: 추출/보존된 파일 수

### code_go_kr_lawdong_change_files.csv

게시글 첨부에서 나온 파일 목록과 파싱 상태다.

현재 상태 요약:

- `PARSED_XLSX`: 4개
- `UNSUPPORTED_HWP`: 68개
- `UNSUPPORTED`: 14개

### code_go_kr_lawdong_change_mapping_candidates.csv

XLSX에서 자동 추출한 변경 전/후 행정구역 매핑 후보다.

주요 컬럼:

- `old_region_name`: 변경 전 지역명
- `old_code`: 변경 전 법정동/기관 코드
- `old_prefix5`: 변경 전 시군구 단위 코드 앞 5자리
- `new_region_name`: 변경 후 지역명
- `new_code`: 변경 후 법정동/기관 코드
- `new_prefix5`: 변경 후 시군구 단위 코드 앞 5자리
- `parser`: 어떤 방식으로 추출했는지
- `note`: 추출 근거

`parser`별 의미:

| 값 | 의미 | 운영 seed 사용 여부 |
|---|---|---|
| `A_TO_E_INSTITUTION` | 변경 전/후 행정기관 또는 관할구역 열에서 직접 추출 | 사용 |
| `ROW_CODE_PAIR_FALLBACK` | 같은 행에서 코드 쌍을 보조적으로 추출 | 진단용 |

예시:

```text
전라남도 목포시(46110) -> 전남광주통합특별시 목포시(12110)
광주광역시 동구(29110) -> 전남광주통합특별시 동구(12200)
```

## 한계

과거 게시글 대부분은 HWP 파일이다. 현재 스크립트는 HWP 본문을 구조화해서 읽지 않는다. 그래서 오래된 변경안내는 원본 파일을 보존하지만, 매핑 후보 CSV에는 자동 반영되지 않을 수 있다.

실서비스용 지역 이력 매핑을 만들 때는 다음 순서가 좋다.

1. XLSX에서 추출된 후보를 우선 사용한다.
2. HWP/HWPX 파일은 별도 파서 또는 수동 검수 대상으로 둔다.
3. 자동 추출 결과를 바로 확정하지 말고 관리자 검수 후 검색용 매핑으로 승격한다.

현재 Mate 통합 seed는 다음 스크립트가 만든다.

```bash
python3 scripts/build_region_seed_from_public_sources.py
```

결과 위치:

```text
outputs/region-reference/
```

## Mate에서 쓰는 의미

이 자료는 과거 공고의 참가가능지역을 현재 지역 필터와 연결하기 위한 근거 데이터다.

예를 들어 과거 공고에는 `광주광역시 동구`로 저장되어 있어도, 현재 필터에서는 `전남광주통합특별시 동구`로 보여줄 수 있다. 이때 원문 지역명은 그대로 보존하고, 검색/추천에서만 변경 이력 매핑을 적용한다.

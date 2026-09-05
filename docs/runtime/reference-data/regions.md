# 지역 기준정보 운영

> 이 문서는 외부 공식 자료를 조사 산출물과 seed로 재현하고, Backend의 현재 지역 마스터와 검색 확장 규칙으로 사용하는 경계를 설명한다.

## 먼저 이해할 용어

| 용어 | 뜻 |
|---|---|
| 지역 마스터 | 현재·과거 시도와 시군구를 코드, 계층, 유효기간으로 보존한 `regions` |
| 지역 이름 색인 | 공식명, 과거명, 별칭을 지역에 연결하는 `region_names` |
| 검색 지역 | 사용자가 현재 화면에서 선택하는 활성 지역 |
| target 지역 | 현재 지역을 선택했을 때 함께 찾을 과거 또는 관련 지역 |
| 검색 매핑 | 검색 지역에서 target 지역으로 확장하는 `region_search_mappings` 규칙 |
| evidence | 매핑 후보가 만들어진 공식 자료 또는 파생 근거 |
| research snapshot | 특정 시점 외부 자료로 재현한 CSV와 원본 파일 묶음 |
| runtime refresh | 운영 중 새 외부 자료를 자동 수집·검증·DB 반영하는 실행 |

지역 기준정보는 출처를 보존한 research snapshot을 재현하고 검증한 seed로 반영한다. 공고별 참가가능지역 수집과 마스터 자료 갱신은 서로 다른 책임이다.

## 자료 재현과 반영 흐름

```mermaid
flowchart LR
    O["외부 공식 자료"] --> A["보존 원본·추출 artifact"]
    A --> S["재현 스크립트"]
    S --> C["master·mapping·evidence CSV"]
    C --> M["Backend migration"]
    M --> R["현재 regions·region_names"]
    M --> Q["검토 대기 search mappings"]
    R --> P["참가가능지역 원문 매칭"]
    Q --> E["승인·auto_apply 시 검색 확장"]
```

화살표가 자동 주기를 뜻하지는 않는다. 앞부분은 사람이 자료를 확보한 뒤 로컬 스크립트와 migration을 만드는 재현 절차다.

## 외부 원천의 역할

현재 research snapshot은 세 계열의 자료를 조합한다.

| 자료 | 확인하는 사실 | 단독으로 확정하지 못하는 것 |
|---|---|---|
| KIKmix 말소코드 포함 자료 | 현재·폐지 코드, 이름, 계층, 생성·말소일 | 폐지 지역의 법적 후속 지역 |
| 법정동 연계정보 | 같은 연결번호의 변경 계보 | 복잡한 분할·통합의 최종 검색 정책 |
| code.go.kr 변경안내 첨부 | 명시된 변경 전·후 코드와 변경 사건 | 자동 검색 적용의 제품 판단 |

행정표준코드관리시스템의 현재·폐지 목록은 코드와 유효기간을 설명한다. “폐지됐다”는 사실만으로 어느 현재 지역 검색에 포함할지는 정할 수 없다.

변경안내 XLSX에서 변경 전·후 기관 코드가 명확한 행은 직접 근거로 쓸 수 있다. HWP, HWPX, 알 수 없는 바이너리 첨부는 현재 원본만 보존하고 자동 파싱하지 않는다.

하위 법정동 이름 겹침과 여러 관계를 잇는 전이 경로는 누락 후보를 찾는 휴리스틱이다. 공식 변경 고시와 같은 강도의 증거로 승격하지 않는다.

## 재현 가능한 research artifact

조사 근거와 provenance는 [지역 정규화 조사 근거](../../research/region-normalization-evidence.md)에 설명되어 있다.

현재 seed 생성기는 `scripts/build_region_seed_from_public_sources.py`이며 결과를 세 역할로 나눈다.

```text
region_master_seed.csv
-> 현재·과거 지역 코드, 이름, 계층, 유효기간

region_search_mapping_seed.csv
-> 현재 검색 지역에서 과거 target으로 향하는 후보

region_search_mapping_evidence_seed.csv
-> 후보별 원본 파일, 행, 연결번호, 겹침 수치와 경로
```

현재 체크인된 research snapshot은 지역 575건, 검색 매핑 후보 206건, evidence 781건이다. 이 수치는 영구 계약이 아니라 현재 artifact를 재현했을 때의 검산값이다.

재생성 스크립트는 외부 최신 자료를 스스로 다운로드하는 운영 collector가 아니다. 지정된 로컬 입력과 이미 수집·추출된 code.go.kr 후보를 읽는다.

따라서 다음 둘을 구분해야 한다.

```text
같은 입력으로 같은 seed를 다시 생성
= reproducible research

새 공지를 주기적으로 발견하고 안전하게 운영 DB를 갱신
= runtime refresh
```

## Seed에서 현재 Backend 마스터까지

지역 테이블 구조는 참가가능지역 모델 migration에 있고, 실제 seed는 뒤 migration에 포함된다.

- `V13__seed_region_master_from_reference_csv.sql`은 `regions`와 `region_names`를 채운다.
- `V14__seed_region_search_mapping_candidates.sql`은 검색 매핑 후보와 evidence를 채운다.

CSV를 운영 서버가 직접 읽는 방식이 아니다. migration 안에 고정된 seed가 애플리케이션 스키마 버전과 함께 적용된다.

`regions`는 현재 지역만 저장하지 않는다. 과거 공고 원문을 설명하고 매칭하기 위해 폐지 지역도 유지한다.

`region_names`는 이름의 종류와 유효기간을 별도로 보존한다. 현재 공식명으로 과거 이름을 덮어쓰지 않는다.

참가가능지역 matcher는 정규화된 이름으로 색인을 찾을 때 비활성 지역도 후보에 포함한다. 과거 공고가 `강원도` 같은 당시 이름을 갖고 있으면 과거 지역 row에 연결할 수 있어야 하기 때문이다.

반면 사용자 필터와 회사 주소의 현재 선택지는 활성이고 삭제되지 않은 지역만 허용한다. “과거 원문을 매칭할 수 있음”과 “새 필터로 선택할 수 있음”은 다른 계약이다.

## 과거 이름과 검색 매핑은 다른 문제다

과거 이름을 정확한 과거 지역에 연결하는 일은 원문 정규화다.

현재 지역을 선택했을 때 과거 지역 공고도 포함하는 일은 검색 확장이다.

```text
공고 원문: 강원도 춘천시
-> region_names로 과거 지역 42110에 연결

사용자 선택: 강원특별자치도 춘천시 51110
-> 승인된 search mapping이 있을 때만 42110도 검색
```

원문 매칭에 성공했다고 자동으로 현재 지역 검색에 포함하지 않는다. 검색 확장은 제품 결과 범위를 넓히므로 별도의 검토 상태가 필요하다.

## `review_status`와 `auto_apply`

검색 매핑은 다음 상태를 가질 수 있다.

| 상태 | 의미 |
|---|---|
| `NEEDS_REVIEW` | 후보는 저장됐지만 운영 검색 적용을 승인하지 않음 |
| `APPROVED` | 관계를 검토해 승인함 |
| `REJECTED` | 자동 검색 관계로 부적절하다고 판단함 |
| `IGNORED` | 현재 운영에서 판단·적용 대상에서 제외함 |

`auto_apply`는 승인 여부와 별개인 실행 스위치다.

현재 공개 검색은 다음 조건을 모두 만족한 매핑만 사용한다.

- `review_status = APPROVED`
- `auto_apply = true`
- 사용자가 선택한 search 지역은 활성·미삭제이고, 매핑은 미삭제임
- 요청일이 매핑 유효기간 안에 있음

target은 과거 지역일 수 있으므로 비활성이어도 된다. `include_descendants=true`이면 target 지역의 직계 하위 시군구도 검색한다.

체크인된 V14 seed 후보는 모두 `NEEDS_REVIEW`, `auto_apply=false`다. migration 직후 상태만 놓고 보면 이 후보들은 운영 검색 범위를 넓히지 않는다.

운영 검색 적용 여부는 실제 매핑의 검토 상태, 적용 스위치와 유효기간으로 판단한다. Seed의 초기 상태만으로 배포 이후 승인 여부를 추정하지 않는다.

## 공고별 참가가능지역 수집의 경계

지역과 관련해 실제로 수행하는 일은 `nara_bid_notice_enrichment_sync`의 참가가능지역 operation이다.

```text
나라장터 참가가능지역 Window 조회
-> 원문 지역명과 JSON을 Backend에 전달
-> Backend가 현재 regions·region_names로 매칭
-> operation complete가 current publication 확정
```

이 흐름은 공고별 참가가능지역을 갱신할 뿐, `regions`, `region_names`, `region_search_mappings` 자체를 새 외부 공식 자료로 갱신하지 않는다.

## 변경 시 지켜야 할 경계

- 원본 공식 파일과 파생 CSV를 같은 증거로 취급하지 않는다.
- 폐지 지역을 현재 이름으로 덮어쓰지 않는다.
- 현재 지역 선택 목록에서는 활성 지역만 노출한다.
- 과거 원문 매칭과 현재 검색 확장을 분리한다.
- 휴리스틱 후보를 검토 없이 `APPROVED`로 만들지 않는다.
- 승인과 실제 검색 적용 스위치를 각각 검산한다.
- 새 evidence가 생겼다고 기존 승인 규칙을 자동 삭제하지 않는다.
- Seed의 원천 기준일과 반영 이력을 확인하고, 재현 시각을 원천의 최신성으로 해석하지 않는다.

## 원천과 배포 검증의 경계

- 원본 기준일·추출 형식·파생 한계는 조사 자료와 artifact의 provenance로 확인한다.
- Migration 적용 이력과 매핑 승인 여부는 배포 DB에서 별도로 확인한다.
- HWP/HWPX 등에서 자동 추출하지 않은 내용은 원본 증거로만 보존한다. 추출된 후보 목록이 모든 공식 변경 사건을 포함한다고 해석하지 않는다.

## 관련 문서

- [참가가능지역](../../domain/bid/participation-region.md)
- [지역 정규화 조사 근거](../../research/region-normalization-evidence.md)
- [공고 보강 수집 operation](../collection/enrichment-operations.md)
- [Source payload 처리](../collection/source-payload-processing.md)

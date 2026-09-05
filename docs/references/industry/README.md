# Industry Reference Snapshots

이 폴더는 업종 마스터 도메인을 설계할 때 참고한 분석 스냅샷을 보관한다.

이 파일들은 운영 DB의 정답 데이터가 아니라, 설계 당시 판단 근거다. 최신 공식 데이터는 나라장터 `업종및근거법규서비스`를 다시 호출해 갱신해야 한다.

## Files

| 파일 | 의미 | 사용 방법 |
|---|---|---|
| `nara_industry_master_2026-07-02_sample.xlsx` | 나라장터 업종 및 근거법규 API에서 수집한 활성 업종 마스터 샘플 | 업종코드, 업종명, 공식 업종분류, 근거법규 필드 확인 |
| `mate_industry_category_proposal_v2.xlsx` | Mate 업종 대분류 v2 제안과 카테고리별 포함 요약 | 대분류 seed, 수동 보정 후보, 구현 검증 참고 |

## Reading Order

1. 먼저 [업종과 면허 제한](../../domain/bid/industry-and-license.md)을 읽는다.
2. 이 폴더의 엑셀은 도메인 문서의 판단 근거와 샘플 데이터로만 본다.
3. 실제 구현 계약은 소유 저장소의 현재 코드와 테스트를 우선하고, 진행 상태와 다음 작업만 Linear에서 확인한다.

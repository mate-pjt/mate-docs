# Bid Notice Query API Workboard

> Archive: 이 파일은 Linear 도입 전 사용하던 과거 진행판이다.
> 현재 작업 상태, 담당, 다음 액션은 Linear에서 관리한다.
> 새 작업은 이 파일이나 `workboard/`에 추가하지 않는다.

## Track

`bid-notice-query-api`

## 현재 위치

나라장터 목록 payload 기반 1차 적재는 완료됐다.

이 track은 적재된 `bid_notices` 데이터를 사용자 화면에서 조회할 수 있게 만드는 단계다.

```text
bid_notices 적재 완료
-> 공고 목록 API
-> 공고 상세 API
-> 이후 업종/지역/첨부파일/AI 파싱 보강
```

## 목적

공고 목록 화면과 공고 상세 화면의 1차 API를 만든다.

1차 상세 화면은 사용자가 제공한 기획 이미지의 섹션 구조를 따르되, 현재 `bid_notices`에 있는 데이터로 채울 수 있는 섹션부터 제공한다.

## 범위

포함:

- 공고 목록 조회
- 공고 단건 상세 조회
- keyword 검색
- 투찰 마감일 범위 검색
- pagination
- 상세 응답의 섹션 구조

제외:

- 정정공고 제외 필터
- 업종/면허 필터
- 참가가능지역 필터
- 회사 조건 기반 추천
- 첨부파일 다운로드/목록/미리보기
- AI 자격조건 파싱
- 관심공고/알림/공유

## Slice Status

| Slice | 내용 | Implement | Test | Review | Inspect |
|---|---|---|---|---|---|
| Q1 | Query use case와 read model 뼈대 | Done | Done | Done | Pending |
| Q2 | 공고 목록 조회 API end-to-end | Done | Done | Done | Pending |
| Q3 | 공고 상세 조회 API end-to-end | Done | Done | Done | Pending |
| Q4 | API 문서와 E2E 확인 | Done | Done | Done | Pending |

## 합의된 정책

- 1차 API는 적재된 `bid_notices` 중심으로 조회한다.
- 상세 응답은 화면 섹션 구조를 반영한다.
- 상세 화면의 업종/지역/첨부파일/원문 미리보기는 후속 수집 전까지 빈 값으로 둔다.
- 정정공고 제외 필터는 1차 목록/상세 API에서 제공하지 않는다.
- 내부 DB PK `id` 기반 상세 조회를 1차로 사용한다.
- 원본키 기반 조회는 추후 필요하면 별도 API로 연다.
- jOOQ generated record는 persistence adapter 밖으로 노출하지 않는다.

## 다음 workflow 후보

- `/test`: 구현 결과와 기존 테스트를 기준으로 독립적으로 판단한다.
- `/review`: 변경된 코드와 설계 문서를 기준으로 독립적으로 판단한다.
- `/inspect`: 최종 QC와 커밋 준비를 담당한다.

## 후속 track 후보

- 공고 업종/면허 제한 수집과 필터
- 공고 참가가능지역 수집과 필터
- 회사 프로필 기반 추천 후보 API
- 첨부파일 다운로드/텍스트 추출
- AI 자격조건 파싱

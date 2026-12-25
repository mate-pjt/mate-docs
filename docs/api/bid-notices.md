# 입찰공고 공개 API

> 입찰공고 목록과 상세 API가 사용자의 탐색 질문을 어떤 데이터 흐름으로 답하는지 설명한다. 실제 필드·오류 계약은 Backend `main`의 Controller, response, 테스트와 OpenAPI가 기준이다.

## 1. 사용자가 해결하려는 문제

나라장터 공고 하나에는 일정과 금액뿐 아니라 공사·물품·용역 구분, 입찰분류, 업종, 참가가능지역, 첨부파일과 개찰 결과가 흩어져 있다. 사용자는 다음 질문에 빠르게 답하고 싶다.

```text
지금 볼 수 있는 공고는 무엇인가?
내가 선택한 지역·업종·금액 조건에 맞는가?
물품·용역 공고의 어느 입찰분류를 보고 있는가?
값이 없다는 것은 미공개인가, 아직 확인하지 못한 것인가, 실패인가?
공고문 파일과 비슷한 진행 공고를 어디서 확인하는가?
```

공개 API는 수집 원문을 그대로 노출하지 않는다. Backend에 정규화되고 마지막으로 정상 발행된 사실을 목록과 상세 화면에 맞게 조립하고, 현재 수집 시도의 상태와 최신성을 별도로 덧붙인다.

## 2. 공개 endpoint와 관리자 경계

현재 이 문서에서 다루는 공개 endpoint는 인증 없이 읽을 수 있다.

| 목적 | 요청 | 응답의 중심 |
| --- | --- | --- |
| 공고 목록 | `GET /api/v1/bid-notices` | 공고 또는 입찰분류 표시 행과 page 정보 |
| 공고 상세 | `GET /api/v1/bid-notices/{id}` | 선택 분류 문맥과 화면 섹션 |
| 일반 첨부 목록 | `GET /api/v1/bid-notices/{id}/attachments` | Backend 첨부 ID, 파일명, 미리보기 유형 |
| 첨부 본문 | `GET /api/v1/bid-notices/{id}/attachments/{attachmentId}/content` | Backend가 중계하는 파일 stream |
| 시공능력 제한 | `GET /api/v1/bid-notices/{id}/construction-capability-limits` | 업종별 요구 시공능력평가금액 |
| 관련 공고 | `GET /api/v1/bid-notices/{id}/related-notices` | 같은 업종·품목 식별값을 가진 활성 최근공고 Slice |

JSON 응답은 공통 응답 envelope의 `data`에 담긴다. 첨부 본문 endpoint만 파일 stream과 Backend가 만든 안전한 HTTP header를 직접 반환한다.

관리자 목록과 운영 정보는 `/api/v1/admin/bid-notices/**`에 있다. 이 경로는 내부 인증을 사용하고 관리 요약, 품질 문제, 원천 trace와 audit 같은 운영 책임을 가진다. 공개 목록과 canonical 행 도구 일부를 공유하더라도 공개 `view`·개인 필터·정렬 계약과 관리자 query는 서로 섞지 않는다.

사용자 목록·상세·관련 공고·첨부·하위 정보는 [사용자 공개 조건](../domain/bid/overview.md#공고-저장과-사용자-공개)을 충족한 공고만 제공한다. 관리자는 공개 전 공고도 운영 목적으로 조회할 수 있다. 분류가 0개인 `NOTICE` 행도 이 공개 조건을 우회하지 않는다.

## 3. 사용자가 응답을 받기까지

```mermaid
flowchart LR
    A["나라장터 원문"] --> B["수집·원문 보존"]
    B --> C["Backend 정규화·보강"]
    C --> D["현재 공개 projection"]
    U["목록 조건"] --> E["canonical 표시 행 생성"]
    D --> E
    E --> F["filter·정렬·pagination"]
    F --> G["목록 응답"]
    G --> H["id + 선택 bidClsfcNo"]
    H --> I["상세와 독립 section 조회"]
```

목록과 상세 조회 자체가 나라장터 수집을 시작하지는 않는다. 이미 저장된 공고와 마지막 정상 공개 사실을 읽는다. 업종·지역·기초금액처럼 별도로 수집되는 section은 마지막 정상 값과 현재 시도의 진행 상태를 함께 보여 준다.

## 4. 목록에서 한 행은 무엇인가

### 4.1 같은 URI의 두 목록 계약

`view`를 생략하면 기존 공고 단위 목록이다. 공고 하나가 목록 한 항목이며 응답의 `row`는 없다.

`view=ALL`, `view=CLOSING_SOON`, `view=RESULT`를 지정하면 입찰분류를 화면 행 identity로 사용하는 목록이다.

두 계약을 섞으면 같은 URL인데도 기대한 count나 정렬이 달라진다. 먼저 차이를 한 표로 보면 다음과 같다.

| 구분 | `view` 없음 | `view` 있음 |
| --- | --- | --- |
| 응답 한 항목 | 공고 1개 | 화면에 표시할 공고·입찰분류 행 1개 |
| identity | 공고 Backend `id` | `(id, NOTICE)` 또는 `(id, bidClsfcNo)` |
| `totalElements` | 필터 뒤 고유 공고 수 | 필터 뒤 canonical 표시 행 수 |
| 공통 조건 | 검색어, 공고 유형, 지역, 업종, 계약방법, page, size | 왼쪽과 같음 |
| 전용 조건 | 원천·진행 상태, 게시일·마감일, 추정가격 | `dateType`, 행 기준 `amountType`, `regionOnly`, `jointContract` |
| 정렬 | 마감일·게시일·추정가격 정렬 | `ALL`은 기본적으로 공고 게시일 최신순, `CLOSING_SOON`은 마감 빠른 순, `RESULT`는 개찰 최신 순 |
| 금지 조합 | `view` 전용 조건을 보내지 않음 | 기존 상태·기간·추정가격 조건과 `view` 정책을 섞지 않음 |

지원하지 않는 두 계약의 조건을 섞거나 알 수 없는 query parameter를 보내면 `400`으로 거절한다.

| `view` | 포함 의미 | 정렬 |
| --- | --- | --- |
| `ALL` | 시작 전 또는 진행 중 공고. `keyword`로 검색하면 아직 마감되지 않은 취소 공고도 포함 | 나라장터 공고 게시일 최신순이 기본이며 마감 빠른 순도 선택 가능 |
| `CLOSING_SOON` | 조회 시점보다 뒤이고 3일 안에 마감하는 활성 공고 | 투찰 마감 빠른 순 |
| `RESULT` | 분류별 최신 재입찰 회차 중 결과가 발표된 행 | 결과 개찰 시각 최신 순 |

`view`가 있는 응답에서 `totalElements`는 고유 공고 수가 아니라 필터 뒤에 화면이 표시할 canonical 행 수다.

### 4.2 0개·1개·여러 분류의 identity

나라장터 공고의 Backend ID만으로는 물품·용역의 분류별 금액과 결과를 구분할 수 없다. 그래서 분류 행 목록은 다음 규칙으로 표시 행을 만든다.

| 공고 | 알려진 입찰분류 | 표시 결과 | 안정적인 identity |
| --- | ---: | --- | --- |
| 공사 | 사용하지 않음 | `NOTICE` 1행 | `(id, NOTICE)` |
| 물품·용역 | 0개 | `NOTICE` 1행 | `(id, NOTICE)` |
| 물품·용역 | 1개 | 해당 `CLASSIFICATION` 1행 | `(id, bidClsfcNo)` |
| 물품·용역 | 2개 이상 | 분류마다 `CLASSIFICATION` 1행 | `(id, bidClsfcNo)` |

`NOTICE`는 가짜 분류번호가 아니다. 아직 분류가 관측되지 않은 공고도 목록에서 사라지지 않게 하는 자리다. 같은 분류가 기초금액, 구매품목과 결과에서 반복 관측돼도 하나의 canonical 분류로 중복 제거한다.

각 항목의 `row`는 다음 정보를 제공한다.

- `kind`: `NOTICE` 또는 `CLASSIFICATION`
- `bidClsfcNo`: 분류 행의 canonical 양의 10진 문자열, 공고 행이면 `null`
- `knownClassificationCount`: 현재 공고에서 알려진 분류 수
- `baseAmount`: 현재 공고 또는 해당 분류의 기초금액

Count와 page는 같은 행 집합과 같은 DB snapshot을 사용한다. 주 정렬 값이 같을 때 공고 ID와 분류번호를 tie-breaker로 사용하므로 page 이동 중 순서가 흔들리지 않는다.

## 5. 목록 필터를 읽는 법

목록 필터는 후보를 제외하는 조건이지 추천 점수가 아니다. 검색어는 공고명, 공고기관명, 수요기관명과 공고번호의 부분 검색이며 공고문 본문이나 첨부파일 내용을 검색하지 않는다.

### 두 계약이 함께 쓰는 조건

- `keyword`, `bidTypes`, `regionCodes`, `industryCodes`, `contractMethods`
- `page`: 0부터 시작하며 기본값은 `0`
- `size`: 기본값은 `20`, 허용 범위는 `1..100`

여러 `regionCodes`와 `industryCodes`는 반복 query parameter로 전달한다. 지역 필터는 참가가능지역을 기준으로 하고, 업종 필터는 마지막 정상 면허제한 결과의 최종 업종 집합을 기준으로 한다.

일반 지역 필터는 선택 지역에 참가 가능한 제한 공고와 정상 확인된 지역 제한 없음 공고를 함께 포함한다. `regionOnly=true`일 때만 선택 지역 제한이 실제로 일치하는 공고로 좁힌다. 업종도 선택 코드가 포함된 공고와 정상 확인된 업종 제한 없음 공고를 포함한다. 아직 확인하지 못했거나 실패한 상태를 “제한 없음”으로 바꾸지 않는다.

### `view`를 생략한 기존 공고 단위 조건

- 원천 상태: `statuses`
- 조회 시점 진행 상태: `progressStates`
- 게시일: `noticePublishedFrom`, `noticePublishedTo`
- 투찰 마감일: `bidCloseFrom`, `bidCloseTo`
- 추정가격: `estimatedPriceMin`, `estimatedPriceMax`
- 정렬: `bidCloseAt,asc`, `noticePublishedAt,desc`, `estimatedPrice,asc`, `estimatedPrice,desc`

### `view`가 있는 분류 행 조건

- `dateType`과 `dateFrom`·`dateTo`: `BID_BEGIN`, `PARTICIPATION_DEADLINE`, `BID_CLOSE` 중 한 날짜 종류의 KST 포함 범위
- `amountType`과 `amountMin`·`amountMax`: `BASE_PRICE`이면 현재 행의 기초금액, `ESTIMATED_PRICE`이면 공고 추정가격의 포함 범위
- `regionOnly`: 선택 지역 제한이 실제로 일치하는 공고만 조회
- `jointContract`: `ALL`, 지역의무 공동도급 `REQUIRED`, 그 밖의 공동수급 가능 `AVAILABLE` 구분

범위 기준값이 없는 행을 다른 금액이나 날짜로 보간해 포함하지 않는다. `RESULT`의 날짜 범위는 개찰일 기준이므로 `dateType`을 받지 않고 `openAt,desc`만 지원한다. 이 `openAt`은 실제 개찰 시각을 우선하고, 아직 없으면 결과의 예정 개찰 시각과 공고 개찰 시각 순으로 사용한다. `ALL`에서 정렬을 생략하면 `noticePublishedAt,desc`를 적용한다. 게시일이 같으면 공고 ID가 큰 순으로, 게시일이 없는 공고는 마지막에 표시한다. `ALL`에서 마감이 가까운 순으로 보려면 `bidCloseAt,asc`를 지정한다. `CLOSING_SOON`은 `bidCloseAt,asc`만 지원한다. `view`가 정한 정책과 기존 상태·기간·금액 조건을 섞거나 알 수 없는 query parameter를 보내면 `400`으로 거절한다.

## 6. 상태와 최신성을 숫자와 따로 본다

목록의 `status`는 나라장터 공고 자체의 상태다.

| 값 | 의미 |
| --- | --- |
| `NORMAL` | 일반 공고 |
| `MODIFIED` | 변경 공고 |
| `CANCELLED` | 취소 공고 |
| `REBID` | 재입찰 공고 |

`progressState`는 일정, 취소 여부와 결과를 조회 시점에 조합한 사용자 표시 상태다. `UPCOMING`, `OPEN`, `CLOSED`, `RESULT_AVAILABLE`, `CANCELLED`를 구분한다. 원천의 공고 상태와 현재 진행 상태는 같은 질문이 아니다.

기초금액, A값, 업종과 참가가능지역 같은 독립 section은 `collectionState`를 제공한다.

- `status`: 요청 전, 대기, 처리 중, 성공, 일부 실패, 실패
- `reasonCode`: 원천 오류 문구 대신 사용하는 안정적인 이유
- `freshness`: 정상 이력 없음(`NO_SUCCESS`), 현재 성공 기준(`CURRENT`), 이전 성공 기준(`STALE`)
- `lastAttemptedAt`, `lastSuccessfulAt`, `sourceVersionAt`: 시도, 마지막 정상 발행과 원천 버전 시각

따라서 `null`, 빈 배열이나 boolean 하나만 보고 “조건 없음”이라고 판단하지 않는다. 예를 들어 `NO_ROWS`는 정상 확인 결과가 0건이라는 뜻이고 `FETCH_FAILED`는 조회·처리 실패다. 현재 시도가 실패해도 이전 정상 값은 남을 수 있으며 이때 값과 `STALE`을 함께 보여 준다.

## 7. 상세는 공고와 선택 분류를 함께 식별한다

```http
GET /api/v1/bid-notices/{id}
GET /api/v1/bid-notices/{id}?bidClsfcNo=2
```

공사는 공고 전체 `NOTICE` 범위만 지원하며 `bidClsfcNo`를 보내면 잘못된 요청이다. 물품·용역에서 query를 생략하면 전체 분류 문맥을 반환하고 특정 분류를 임의 선택하지 않는다. 목록의 분류 행을 열 때는 같은 `row.bidClsfcNo`를 상세 query로 전달한다.

`classificationContext`는 `scope`, `selectedBidClsfcNo`, `knownClassificationCount`와 숫자 의미 순서로 정렬된 전체 `classifications`를 돌려준다. 현재 공고가 소유하지 않은 분류를 요청하면 `404`다.

상세는 화면 책임에 따라 다음 section으로 나뉜다.

- `header`, `sourceKey`: 공고명, 업무 유형, 변경·취소 정보와 나라장터 원본키
- `amount`: 예산, 추정가격, 부가세, 사업금액, 기초금액, A값·낙찰하한율 상태
- `procedure`, `jointSupply`: 입찰·계약·낙찰 방식과 공동수급 메타데이터
- `agencies`: 공고기관, 수요기관, 담당자와 발주 지역
- `eligibility`: 업종·지역 제한, 현장설명·PQ 등 구조화된 조건과 수집 상태
- `schedule`: 게시, 참가자격등록 마감, 입찰 시작·마감과 개찰 시각
- `originalNotice`: 나라장터 원문 URL과 원문 미리보기 가능 여부

### 공개 상세에 없는 자격사항

현재 공개 상세 응답에는 공고의 긴 자연어 `자격사항` 본문이 없다. `originalNotice.available`도 현재 `false`이며 원문 URL만 제공한다. 화면이나 다른 서비스가 저장된 다른 문자열을 자격사항 본문인 것처럼 끼워 넣어서는 안 된다.

이 경계는 구조화된 자격 조건이 없다는 뜻이 아니다. 상세의 `eligibility.industries`, `eligibility.participationRegions`, 제한 여부와 수집 상태는 현재 공개 계약이다. 시공능력평가금액 제한은 별도 `/construction-capability-limits` endpoint에서 원문 업종, 요구 금액과 현재 업종 매핑 상태로 제공한다. 긴 자연어 자격사항, 구조화 업종·지역, 시공능력 제한은 서로 다른 사실이다.

### 분류별 결과 상태와 전체 회차

개찰결과 조회는 기존 공고 단위 상태를 호환 필드로 유지하되, Admin의 분류 행 판정에는
`classificationStates`를 사용한다.

```http
GET /api/v1/bid-notices/{bidNoticeId}/bid-results?bidClsfcNo={optional}
```

| `completeness` | 의미 |
|---|---|
| `RESULTS_AVAILABLE` | 해당 분류에 저장된 active 결과 회차가 하나 이상 있다. |
| `NOT_PUBLISHED` | 최신 확인이 성공했지만 현재 공개된 결과가 없다. |
| `NOT_EVALUATED` | 미요청·대기·처리·실패·부분 실패 중 하나이며 `sectionCollectionState`로 원인을 구분한다. |

query가 없으면 canonical 분류마다 `classificationStates`가 정확히 한 건씩 있고, 모든
분류의 모든 active 결과 회차를 반환한다. query가 있으면 선택 분류의 state와 회차만
반환한다. 결과는 분류번호 숫자 의미 오름차순, 같은 분류의 `rbidNo` 숫자 의미 내림차순,
동일 identity에서는 `bidResultId` 내림차순으로 고정한다.

공고 단위 `sectionCollectionState`는 전체 경고와 기존 소비자 호환을 위한 값이다. Admin은
이를 각 분류 행에 복사하지 않는다. 화면에서는 `classificationStates[n]`의 completeness와
collection state를 같은 `bidClsfcNo`의 결과 목록과 조합한다.

과거 회차의 참가업체도 최신 회차로 치환하지 않는다.

```http
GET /api/v1/bid-notices/{bidNoticeId}/bid-results/{bidResultId}/participants
```

요청한 active `bidResultId`가 해당 공고에 속하면 최신 여부와 관계없이 정확한 회차를
조회한다. 다른 공고의 결과, 존재하지 않는 결과, 삭제된 결과는 조회하지 않는다.

## 8. 첨부파일 미리보기와 다운로드 중계

첨부파일은 기본 상세 안에 끼워 넣지 않고 독립 section으로 조회한다.

```mermaid
sequenceDiagram
    participant UI as 사용자 화면
    participant API as Mate Backend
    participant DB as 첨부 metadata
    participant N as 나라장터
    UI->>API: GET /{id}/attachments
    API->>DB: 활성 첨부 조회
    API-->>UI: attachmentId, fileName, previewType
    UI->>API: GET /{id}/attachments/{attachmentId}/content
    API->>DB: 공고와 첨부 소유 관계 확인
    API->>API: 원천 URL·형식·동시 stream 한도 검증
    API->>N: 검증된 HTTPS stream 열기
    N-->>API: 파일 bytes
    API-->>UI: 안전한 Content-Type·Disposition으로 streaming
```

목록 응답은 원천 URL을 노출하지 않는다. `previewType`은 확장자 정책에 따라 `PDF`, `IMAGE`, `HWPX`, `SPREADSHEET`, `NONE` 중 하나다.

본문 endpoint의 `disposition`은 다음 두 값만 받는다.

- 생략 또는 `attachment`: 다운로드
- `inline`: 지원 형식의 미리보기

`inline`은 파일 형식별 크기 제한을 통과하고 원천 `Content-Length`를 확인할 수 있을 때만 허용한다. 지원하지 않는 형식, 크기 초과, 원천 timeout·오류와 동시 stream 한도 초과는 서로 다른 오류로 응답한다. Backend는 원천 URL과 redirect를 다시 검증하고 파일명을 정리한 뒤 stream을 닫을 책임까지 가진다.

## 9. 관련 공고는 추천 점수가 아니다

```http
GET /api/v1/bid-notices/{id}/related-notices
GET /api/v1/bid-notices/{id}/related-notices?bidClsfcNo=2&page=0&size=20
```

관련 공고는 현재 공고 또는 선택 분류의 저장된 공식 식별값에서 출발한다.

- 공사: 업종 코드 exact match
- 물품: 세부품명번호, 없으면 품목분류번호 exact match
- 용역: 업종 코드, 없으면 세부품명번호, 없으면 품목분류번호 exact match

비교 기준 공고는 사용자 공개 상태이고 삭제되지 않았다면 마감·취소 후에도 사용할 수 있다. 추천 결과에서는 기준 공고 자신, 아직 사용자 공개되지 않은 공고, 삭제·취소 공고와 마감이 지난 공고를 제외하고 공고 게시 시각 최신순으로 정렬한다. 지역과 금액은 카드 표시값일 뿐 관련성 판단이나 점수 계산에 쓰지 않는다.

응답의 `relationType`은 실제 적용한 `INDUSTRY`, `DETAILED_ITEM`, `ITEM_CLASSIFICATION` 중 하나이며 기준을 만들 수 없으면 `null`이다. 응답은 `totalElements`가 없는 Slice로 `page`, 요청한 `size`, `hasNext`만 제공한다. AI 추천, 참가 가능 확정 또는 관련도 퍼센트로 해석하지 않는다.

## 10. 구현을 확인할 때

- 생성된 OpenAPI 문서에서 path, query, response schema와 보안 경계를 확인한다.
- Controller 테스트에서 공개 접근, binding, 잘못된 조합과 공통 오류 응답을 확인한다.
- Service와 persistence 테스트에서 0·1·다중 분류 identity, 같은 snapshot의 count/page, 상태·최신성, 첨부 중계와 관련 공고 조건을 확인한다.
- 진행 현황이나 완료율은 이 문서에 덧붙이지 않고 Linear에서 확인한다.

## 11. 관련 문서

- [입찰공고 도메인](../domain/bid/README.md)
- [입찰분류와 목록 행](../domain/bid/classification-and-list-rows.md)
- [공고 찾기와 관련 공고](../domain/bid/matching-and-related-notices.md)
- [입찰 금액과 개찰·낙찰 결과](../domain/bid/amounts-and-results.md)
- [입찰분류 행 identity와 pagination 결정](../decisions/ADR-0013-classification-row-query-identity-and-pagination.md)
- [공고 보강 수집 Runtime](../runtime/collection/enrichment-operations.md)

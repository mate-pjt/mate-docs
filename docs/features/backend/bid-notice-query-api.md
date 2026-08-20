# Bid Notice Query API

## 1. 기능 목적

이미 적재된 `bid_notices` 데이터를 사용자 화면에서 목록과 상세로 조회할 수 있게 한다.

이 기능은 나라장터 원본 수집과 정규화가 끝난 뒤, 사용자가 실제로 공고를 탐색하고 판단하는 첫 번째 조회 API다.

```mermaid
flowchart LR
    A["나라장터 수집"] --> B["Source Payload 저장"]
    B --> C["bid_notices 정규화"]
    C --> D["공고 목록 API"]
    D --> E["공고 상세 API"]
```

## 2. 배경 지식

Mate는 나라장터 원본 JSON을 그대로 화면에 노출하지 않는다.

원본은 보존하고, 사용자 탐색과 추천에 필요한 핵심 필드는 `bid_notices`에 정규화한다.

1차 조회 API는 이 정규화된 기본 공고 데이터를 안정적으로 내려주는 데 집중한다.

## 3. 요구사항 해석

공고 목록은 여러 공고를 빠르게 훑는 화면이다.

따라서 목록 API는 카드나 행에 필요한 최소 정보만 내려준다.

공고 상세는 사용자가 특정 공고에 참여할지 판단하는 화면이다.

따라서 상세 API는 화면 섹션 구조에 맞춰 원본키, 헤더, 금액, 기관, 참여자격, 일정, 첨부파일, 원문 정보를 나눠 내려준다.

## 4. 핵심 설계

```mermaid
flowchart TD
    A["Controller<br/>HTTP request DTO"] --> B["UseCase<br/>Query/Result"]
    B --> C["Persistence Port<br/>Read model"]
    C --> D["jOOQ Adapter<br/>bid_notices 조회"]
    D --> C
    C --> B
    B --> E["Response DTO<br/>CommonResponse"]
```

핵심 원칙은 다음과 같다.

- Controller DTO는 외부 API 계약으로 둔다.
- UseCase query/result와 persistence read model을 분리한다.
- jOOQ generated record는 persistence adapter 밖으로 내보내지 않는다.
- 모든 Controller 응답은 `CommonResponse<T>`로 감싼다.
- 목록과 상세 모두 soft-deleted row는 제외한다.

## 5. API 흐름

### 목록 조회

```http
GET /api/v1/bid-notices
```

지원 조건:

- `keyword`: 공고명, 공고기관명, 수요기관명, 공고번호 부분 검색
- `bidCloseFrom`, `bidCloseTo`: KST 날짜 기준 투찰 마감일 범위
- `page`, `size`: 0-based pagination
- `sort`: 1차는 `bidCloseAt,asc`

기본 정렬:

```text
bid_end_date ASC NULLS LAST
id DESC
```

마감일이 가까운 공고를 먼저 보여주고, 같은 마감일에서는 저장 순서가 흔들리지 않도록 `id`를 보조 정렬로 사용한다.

### 상세 조회

```http
GET /api/v1/bid-notices/{id}
```

1차에서는 backend 내부 공고 PK인 `id`로 조회한다.

원본키 기반 공유 URL이 필요해지면 `bidNtceNo`, `bidNtceOrd` 기반 API를 별도로 추가한다.

## 6. 상세 응답 정책

상세 응답은 화면 섹션 구조를 따른다.

- `sourceKey`: 나라장터 공고번호와 차수
- `header`: 공고명, 업무 구분, 상태, 원문 URL
- `amount`: 예산, 추정가격, 기초금액, 낙찰하한율, 순공사비, 기초금액 공개 상태와 A 정보 획득 상태
- `agencies`: 공고기관, 수요기관, 발주 지역
- `eligibility`: 참여자격 요약 boolean과 방식 필드
- `schedule`: 입찰 시작, 투찰 마감, 개찰 일시
- `attachments`: 1차에서는 빈 배열
- `originalNotice`: 1차에서는 `available=false`, 원문 URL만 제공

기초금액과 순공사비는 공고 기본 행이 아니라 공고별 기초금액 상태에서 읽는다. A 정보는 `hasAValue` boolean으로 단순화하지 않고 `aValueAcquisitionStatus`로 공개 전, 적용 대상 아님과 구성항목 복구 필요를 구분한다.

현재 `bid_notices`에 없는 업종, 참가가능지역, 첨부파일 본문은 빈 값으로 둔다.

이는 프론트가 "아직 수집 전" 상태와 "조건 없음" 상태를 후속 기획에서 분리할 수 있게 하기 위한 1차 정책이다.

## 7. 테스트 전략

테스트는 세 경계를 나눠 검증한다.

- Service: query 변환, page metadata, 상세 not-found 예외 전환
- Controller: `CommonResponse` JSON shape, query parameter validation, 공개 접근, 404 응답
- Persistence: jOOQ 조건, keyword 검색, KST 날짜 범위, soft-delete 제외, pagination, 상세 mapping

Q4 test workflow에서는 새 `@SpringBootTest` E2E를 추가하지 않기로 했다. Q4는 production behavior를 바꾸지 않는 문서/최종 확인 slice이고, 목록/상세 endpoint 동작은 기존 controller, service, persistence focused test가 담당한다.

Swagger UI 렌더링이나 문서 자동화 검증이 필요하면 inspect workflow 또는 별도 API documentation automation track에서 다룬다.

## 8. 운영/확장 고려

이번 track은 추천이나 고급 필터를 포함하지 않는다.

후속 track에서 확장할 후보는 다음과 같다.

- 업종/면허 제한 수집과 필터
- 참가가능지역 수집과 필터
- 회사 프로필 기반 추천 후보 API
- 첨부파일 다운로드와 텍스트 추출
- AI 자격조건 파싱

상세 응답은 이미 섹션 구조로 나뉘어 있으므로, 후속 데이터가 들어오면 해당 섹션의 빈 배열이나 `available=false` 값을 실제 데이터로 교체하는 방식으로 확장한다.

## 9. 관련 문서

- [공고 도메인](../../domain/bid-notice.md)
- [공고 추천 도메인과 데이터 적재 흐름](../../domain/bid-notice-recommendation-flow.md)
- [공고 기초금액과 A값 도메인](../../domain/bid-notice-base-amount.md)
- [Backend jOOQ 정책](../../architecture/backend-jooq.md)
- [bid-notice-query-api archived workboard](../../../workboard/bid-notice-query-api.md)

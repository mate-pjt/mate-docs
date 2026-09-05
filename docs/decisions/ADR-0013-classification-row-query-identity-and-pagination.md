# ADR-0013 공고 분류번호를 안정적인 목록 row와 pagination 단위로 사용

## 상태

Accepted

## 상황과 문제

나라장터 공고 하나는 물품·용역 분류번호(`bidClsfcNo`)를 0개, 1개 또는 여러 개 가질 수 있다. 사용자는 분류별 기초금액, 구매품목과 결과를 비교하므로 다중 분류 공고를 한 row로 합치면 어느 분류의 값인지 모호해진다.

그렇다고 분류 자료를 그대로 join하면 같은 분류가 기초금액, 구매품목과 결과에 각각 나타날 때 중복 row가 생긴다. 분류가 아직 없는 공고는 목록에서 사라질 수 있고, count는 공고 수인데 page는 분류 row 수가 되는 오류도 생긴다. 정렬 값이 같은 row 사이의 순서가 고정되지 않으면 다음 페이지를 열 때 누락이나 중복이 발생한다.

공개 목록과 관리자 목록은 공통 자료를 보지만 목적이 다르다. 공개 목록의 개인 필터와 “마감 임박/결과” 의미가 관리자 검색·정렬 수정 때문에 바뀌거나, 반대로 관리자 query가 공개 목록 결과에 스며들어서는 안 된다.

## 검토한 대안

### 공고 하나를 항상 한 row로 표시

Pagination은 단순하지만 다중 분류 공고의 분류별 금액과 이동 대상이 모호하다.

### Source table join 결과를 그대로 표시

구현은 빠르지만 같은 분류의 여러 관측이 중복 row가 되고, source 추가가 사용자에게 보이는 row 수를 바꾼다.

### 공고 안의 분류를 JSON 배열로 묶기

공고 수와 page 수는 일치하지만 분류별 정렬·filter·detail link와 금액 표현이 어려워진다.

### Canonical display row를 먼저 만든 뒤 조회

화면 identity와 pagination 의미를 고정할 수 있다. 대신 모든 count·page·fact query가 같은 row 계약을 따라야 한다.

## 결정

분류를 사용하는 현재 공개 view 목록과 관리자 목록은 다음 canonical display row를 pagination 단위로 삼는다. Canonical은 여러 원본 관측을 합쳐도 같은 의미에는 하나만 존재하는 대표 표현이라는 뜻이다.

| 공고와 관측 | 표시 row |
|---|---|
| 공사 공고 | 분류가 없는 `NOTICE` row 1개 |
| 물품·용역, 알려진 분류 0개 | 분류가 없는 `NOTICE` row 1개 |
| 물품·용역, 알려진 분류 1개 | 해당 `CLASSIFICATION` row 1개 |
| 물품·용역, 알려진 분류 여러 개 | 분류번호마다 `CLASSIFICATION` row 1개 |

따라서 안정적인 row identity는 `(bidNoticeId, NOTICE)` 또는 `(bidNoticeId, canonicalBidClsfcNo)`다. `NOTICE`는 “분류 관측이 아직 없어도 공고를 표시하는 자리”이지 가짜 분류번호가 아니다.

Canonical 분류 집합은 활성 기초금액 관측, 구매품목 관측과 분류별 최신 결과 관측을 union한 뒤 `(bidNoticeId, bidClsfcNo)`로 중복 제거한다. Soft-deleted 관측과 공고 유형에 맞지 않는 분류는 제외한다. 같은 분류가 새 source에서 한 번 더 발견돼도 display identity와 row 수는 변하지 않는다.

Count와 page는 반드시 같은 display row relation과 filter를 사용한다. `totalElements`는 고유 공고 수가 아니라 현재 query가 표시할 row 수다. Row별 금액과 결과도 같은 identity에 연결한다. 공사는 공고 단위 금액을, 물품·용역은 해당 분류 금액을 사용한다.

Pagination 순서는 완전하게 결정적이어야 한다. 공개 목록은 view의 주 정렬 값 뒤에 공고 ID와 canonical 분류 순서를 붙인다. 관리자는 선택한 주 정렬 값 뒤에 같은 두 tie-breaker를 붙인다. 분류번호는 정수 변환 대신 숫자 문자열의 길이와 사전식 순서로 비교해 `1, 2, 10`의 숫자 의미를 보존하고 매우 긴 번호도 overflow 없이 정렬한다. 분류가 없는 `NOTICE` row의 위치도 명시적으로 고정한다.

Count, page와 후속 fact 조회는 한 `REPEATABLE_READ` transaction에서 같은 DB snapshot을 본다. 이는 조회 도중 새 관측이 들어와 count와 rows가 서로 다른 시점을 보는 위험을 줄인다.

공개와 관리자는 canonical row 생성, 공통 공고 조건과 분류 정렬 도구만 공유한다. 최종 query specification은 각각 `Public...QuerySpecFactory`와 `Admin...QuerySpecFactory`에서 만든다. 공개 view·개인 필터·결과 선택 규칙은 공개 factory에, 관리자 filter·sort와 현재 row 금액 규칙은 관리자 factory에 둔다.

관리자 row page query가 받는 내부 notice query에는 admin query가 이미 섞여 있으면 안 된다는 invariant를 둔다. 관리자 조건은 admin factory가 한 번만 적용한다. 이 경계는 한쪽 기능 수정이 다른 쪽의 row 수, filter 또는 순서를 우연히 바꾸는 것을 막는다.

## 결과와 대가

좋아지는 점:

- 0·1·다중 분류 공고가 사라지거나 중복되지 않고 예측 가능한 row가 된다.
- 목록 row, 금액과 detail URL이 같은 분류 identity를 사용한다.
- Count와 page의 단위가 같고 tie-breaker가 있어 페이지 이동이 안정적이다.
- 새 관측 source를 추가해도 canonical identity가 같으면 사용자 row가 늘지 않는다.
- 공개와 관리자 정책을 독립적으로 발전시키면서 row 생성 도구는 재사용한다.

감수하는 점:

- 한 공고가 여러 display row를 차지하므로 `totalElements`를 공고 수로 해석할 수 없다.
- Source union, dedup, row fact와 count 조건을 함께 유지해야 한다.
- 같은 snapshot을 위한 transaction과 안정 정렬 key가 query 비용을 늘린다.
- 기존의 분류를 사용하지 않는 공개 query까지 이 ADR의 row 계약으로 간주해서는 안 된다.

## 현재 구현 근거

- Backend classification row source는 공사, 0개, 1개와 다중 분류를 위 표의 row로 투영한다.
- Public view와 admin persistence test는 count와 page가 같은 row 집합을 사용하고 여러 page에서 identity가 안정적인지 검증한다.
- 정렬 test는 `1, 2, 10`과 정수 범위를 넘는 긴 분류번호의 순서를 검증한다.
- Public/admin service는 목록 조립을 `REPEATABLE_READ` transaction에서 수행한다.
- Web 참고 구현은 분류번호별 row를 유지하고 detail URL에 해당 `bidClsfcNo`를 전달한다.

## 관련 문서

- [입찰분류와 목록 행](../domain/bid/classification-and-list-rows.md)
- [입찰 금액과 개찰·낙찰 결과](../domain/bid/amounts-and-results.md)
- [입찰공고 공개 API](../api/bid-notices.md)
- [jOOQ와 트랜잭션 경계](../architecture/persistence/jooq-and-transaction-boundaries.md)

# ADR-0007 A값 구성항목을 승인·유효기간·재처리로 관리

## 상태

Accepted

## 상황과 문제

나라장터의 A값은 입찰가격 평가에서 제외하거나 별도로 반영하는 비용 항목들의 합계다. 국민연금, 건강보험료처럼 알려진 항목도 있지만 원본 API에 새 field가 추가되거나 같은 field의 업무 의미가 바뀔 수 있다.

새 field를 코드 enum에만 넣으면 배포 전까지 값을 반영할 수 없고, 언제부터 어떤 의미였는지 남기기 어렵다. 반대로 이름만 보고 자동 승인하면 알 수 없는 금액을 잘못 분류해 공고 금액과 추천 결과를 바꿀 수 있다. 과거 Source Payload를 새 정의로 다시 계산할 때도 현재 값과 오래된 값이 서로 덮어쓰지 않는 기준이 필요하다.

## 검토한 대안

### 코드 enum과 배포로만 관리

타입은 단순하지만 새 항목 발견, 운영 승인과 과거 재처리가 매번 코드 변경에 묶인다.

### 처음 본 field를 자동 승인

수집 중단은 줄지만 field 이름의 오해가 곧 domain 금액 오류가 된다.

### 후보를 별도 table로 복사한 뒤 승인

승인 전후 자료는 분명하지만 같은 field의 identity와 이력을 두 저장소에서 동기화해야 한다.

### 정의 자체에 상태와 유효기간을 두고 비동기 재처리

발견 증거, 승인 결정과 적용 기간을 한 수명주기로 남길 수 있다. 대신 승인과 재처리 상태가 추가된다.

## 결정

A값 항목을 코드 enum이 아니라 versioned definition으로 관리한다. Definition에는 원본 field, Mate의 component code와 이름, 합산 여부 또는 flag 성격, 적용 구간, 상태, 발견·승인 근거를 저장한다.

현재 표준으로 확인된 여덟 항목은 migration에서 `APPROVED` system definition으로 시작한다. 이후 처음 발견한 알 수 없는 field는 값을 버리지 않고 definition과 원본 관측을 남기되 `NEEDS_REVIEW`로 둔다. 같은 원본 field와 시작 시각의 중복 후보는 하나로 수렴한다.

상태는 다음 의미를 갖는다.

- `NEEDS_REVIEW`: 발견됐지만 domain 의미를 확정하지 않음
- `APPROVED`: 승인된 유효 구간에서 계산에 사용할 수 있음
- `REJECTED`: 사용하지 않기로 결정했지만 발견과 판단 증거는 보존함

승인 요청은 component code·이름·포함 여부·flag 여부·유효 시작 시각·원본과 schema version·승인자를 명시한다. 유효 구간은 시작을 포함하고 끝을 제외하는 `[effectiveFrom, effectiveTo)`다.

같은 승인 내용을 다시 보내면 멱등하게 같은 결과를 반환한다. 이미 승인된 definition을 다른 내용으로 바꾸거나 승인 뒤 component code를 수정하는 것은 허용하지 않는다. 같은 source field 또는 component code의 승인 구간이 겹치지 않게 DB exclusion constraint로 막는다.

새 version을 승인할 때 이전의 열린 구간은 새 시작 시각에서 닫는다. 같은 component의 이전 human-approved version 재처리가 완료되지 않았다면 다음 version 승인을 받지 않는다. Definition 승인과 `PENDING` reprocess request 생성은 한 transaction에서 확정한다.

재처리는 승인 HTTP 요청 안에서 동기 실행하지 않는다. 별도 worker가 Source Payload ID cursor와 제한된 batch로 건설 공고의 `BASE_AMOUNT`와 `A_VALUE` 원본을 다시 읽는다. 각 item 실패를 기록하고 다음 item을 계속하며, 저장된 cursor에서 재시작한다. 일시적인 DB 오류는 1·2·4·8분 뒤 재시도하고 다섯 번째 실패에서 request를 `FAILED`로 닫는다. 수동 재시도도 같은 request와 cursor를 이어 쓴다.

재처리 대상은 승인 적용 시각 이후 수집된 관련 원본이다. 같은 공고·분류에 여러 금액 관측이 있으면 `A_VALUE`가 더 구체적인 자료이므로 `BASE_AMOUNT`보다 우선한다. `BASE_AMOUNT`는 기존 `A_VALUE` 결과를 덮지 못한다. 같은 원본 종류 안에서는 더 늦게 수집된 값이 우선하고, 같은 시각·같은 값은 멱등이며 같은 시각·다른 값은 충돌 실패로 남긴다.

## 결과와 대가

좋아지는 점:

- 알 수 없는 field를 유실하지 않으면서 검토 전 자동 반영을 막는다.
- 승인자, 의미와 유효기간이 남아 과거 계산을 재현할 수 있다.
- DB 제약이 중복·겹침·승인 후 identity 변경을 방지한다.
- 큰 과거 자료를 짧은 batch로 재처리하고 실패 지점부터 복구할 수 있다.
- 자료 출처와 수집 시각의 우선순위가 명시돼 오래된 재처리가 최신 값을 되돌리지 않는다.

감수하는 점:

- 새 field는 운영 승인이 끝날 때까지 계산에 반영되지 않는다.
- Definition, reprocess request, cursor와 item failure를 함께 운영해야 한다.
- 잘못 승인한 version을 제자리 수정할 수 없으므로 새 유효 구간과 재처리로 바로잡아야 한다.
- 승인 완료와 모든 과거 공고의 재계산 완료 사이에 시간이 존재한다.

## 현재 구현 근거

- Migration은 definition, 공고별 A값 component와 reprocess request table 및 여덟 system definition을 만든다.
- DB 제약과 trigger는 승인 구간 중첩과 승인 뒤 component code 변경을 막는다.
- 승인 adapter는 관련 definition을 일정한 순서로 잠그고, 멱등 replay, 이전 구간 종료와 reprocess request 생성을 한 transaction에서 처리한다.
- Reprocess worker는 payload ID cursor, batch, item failure와 저장된 retry schedule을 사용한다.
- Persistence test는 신규 후보 수렴, 승인 충돌, 유효기간, 재처리 재개와 `A_VALUE` 우선 freshness 규칙을 검증한다.

## 관련 문서

- [입찰 금액과 개찰·낙찰 결과](../domain/bid/amounts-and-results.md)
- [공고 보강 수집 operation](../runtime/collection/enrichment-operations.md)
- [Source payload 처리](../runtime/collection/source-payload-processing.md)

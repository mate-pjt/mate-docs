# 개찰·낙찰 결과 수집

> 이 문서는 현재 `mate-bid-result-sync`와 `mate-bid-result-backfill`이 개찰 요약에서 세부 결과까지 수집하는 실행 계약을 설명한다.

## 먼저 이해할 용어

| 용어 | 뜻 |
|---|---|
| 개찰 | 제출된 입찰서를 열어 참여업체, 금액, 순위 같은 결과를 확인하는 단계 |
| 최종 낙찰 | 개찰 뒤 최종 계약 상대와 낙찰금액이 공식 등록된 단계 |
| 결과 실행 | 한 공고 안의 `입찰분류번호 + 재입찰번호` 조합 |
| summary target | 공고번호로 개찰 요약을 확인하는 1단계 대상 |
| detail target | summary에서 발견한 결과 실행을 바탕으로 세부 원천을 확인하는 2단계 대상 |
| source observation | 원천별 `HAS_ROWS`, `NO_ROWS`, `FETCH_FAILED` 관측 상태 |
| recheck state | 자동 확인이 `ACTIVE`, `EXHAUSTED`, `COMPLETED` 중 어디에 있는지 나타내는 상태 |

개찰과 낙찰은 동시에 공개된다고 가정하지 않는다. 개찰은 끝났지만 최종 낙찰자가 아직 없는 `AWARD_PENDING`은 정상적인 중간 상태다.

## 하나의 operation, 두 단계

Collection Run에는 `BID_RESULT` operation 하나만 등록한다. 내부에서 summary와 detail 단계를 나누는 이유는 세부 대상이 개찰 요약을 처리한 뒤에야 정해지기 때문이다.

```mermaid
flowchart TD
    S["summary target 또는 Window"] --> O["개찰 요약 원문"]
    O --> J["summary Job terminal"]
    J --> D["detail target snapshot"]
    D --> C["참여업체·낙찰·유찰·재입찰·예비가격"]
    C --> F["final readiness"]
    F --> X["BID_RESULT complete"]
```

summary readiness는 원문 전달 완료만 보지 않는다. target outcome과 원문 Processing Job이 모두 terminal인지 확인한다.

detail snapshot을 만든 뒤에는 대상 목록을 다시 계산하지 않는다. 같은 Run을 재시도하면 저장된 marker와 target 수를 검산하고 같은 snapshot을 돌려준다.

## 현재 실행 경로

### 정기 재확인

`mate-bid-result-sync`는 5분마다 실행하며 동시 Run은 하나다.

Backend가 `nextCheckAt`이 지난 재확인 상태를 최대 100건 선택한다. 공고 하나에 여러 recheck state가 있더라도 같은 공고의 summary 호출 하나로 묶고, 선택된 state를 target에 reservation으로 연결한다.

```text
due state 잠금
-> Collection Run과 summary target snapshot 저장
-> 업무 유형별 개찰 요약 단건 호출
-> summary 처리 완료
-> detail target snapshot 생성
-> unresolved detail target 수집
-> operation complete
```

대상이 0건이어도 Backend는 0건 recheck marker를 저장한다. 이 marker가 있어야 summary workload가 명시적으로 비었음을 증명하고, 0건 detail snapshot과 정상 완료로 진행할 수 있다.

### 수동 Backfill

`mate-bid-result-backfill`은 schedule이 없는 운영자 실행용 DAG다. 입력 Window는 timezone이 있는 분 경계여야 하고, 한 Run은 0보다 크고 최대 하루인 범위만 허용한다.

Backfill은 공사·물품·용역 개찰 요약의 첫 페이지를 각각 수집한다. 첫 페이지 원문을 Backend에 보존한 뒤 `totalCount`로 나머지 페이지를 계산한다.

후속 페이지의 `totalCount`가 첫 페이지와 다르거나 예상 페이지가 빠지면 detail snapshot을 만들지 않는다. detail target이 100건을 넘으면 일부만 잘라 완료하지 않고 범위를 더 작게 나누도록 거부한다.

## 나라장터 원천의 차이

현재 원천은 의미상 여섯 그룹, 실제 operation은 열두 개다.

| 의미 | 공사·물품·용역 차이 | target 결합 |
|---|---|---|
| 개찰 요약 | 업무 유형별 3개 operation | 공고 단위 summary |
| 참여업체 | 공통 1개 operation | 결과 실행 단위 |
| 최종 낙찰 | 업무 유형별 3개 operation | 공고 단위 detail |
| 유찰 상세 | 공통 1개 operation | 결과 실행 단위 |
| 재입찰 상세 | 공통 1개 operation | 결과 실행 단위 |
| 복수예비가격 | 업무 유형별 3개 operation | 공고 단위 detail |

업무 유형별 원천은 다른 endpoint뿐 아니라 허용 업무 유형도 계약으로 검증한다. 공사 최종 낙찰 원문을 물품 공고에 적용할 수 없다.

공통 참여업체·유찰·재입찰 원천은 세 업무 유형을 모두 허용한다. 다만 요청 target이 가리키는 공고와 결과 실행 identity는 정확히 일치해야 한다.

원천별 최신성 기준도 다르다.

- 개찰 요약: 공식 입력시각이 있으면 사용하고 없으면 원문 수집시각을 사용한다.
- 최종 낙찰: 공식 등록시각이 필수다.
- 복수예비가격: 공식 입력시각이 필수다.
- 참여업체·유찰·재입찰: 원문 수집시각을 사용한다.

이 차이를 무시하고 하나의 공통 timestamp로 최신성을 비교하지 않는다.

## 결과 identity

한 공고에 여러 입찰분류가 있고 같은 분류가 재입찰될 수 있다.

```text
공식 원천 key
= bidNtceNo + bidNtceOrd + bidClsfcNo + rbidNo

Backend 결과 실행 key
= bidNoticeId + bidClsfcNo + rbidNo
```

`bidClsfcNo`는 입찰분류번호, `rbidNo`는 세 자리 재입찰 회차다. 둘을 생략하고 공고당 결과 하나만 저장하면 분류별 결과와 재입찰 이력을 서로 덮어쓴다.

summary는 발견한 모든 결과 실행을 정규화한다. 같은 공고의 여러 결과는 참여업체·유찰·재입찰처럼 실행별 원천에서는 각각 target이 되고, 최종 낙찰·복수예비가격처럼 공고번호 조회 원천에서는 공고당 target 하나로 합쳐진다.

재입찰 상세가 새 회차를 가리키면 기존 실행을 바꾸는 대신 새 `rbidNo` 결과 실행을 만든다. 요청한 회차와 응답 회차의 순서가 모순되면 item 실패로 격리한다.

## 개찰 상태와 낙찰 상태를 분리해서 읽는다

공고별 결과 실행의 현재 상태는 다음 흐름을 가질 수 있다.

```text
NOT_PUBLISHED
-> OPENED
-> AWARD_PENDING
-> AWARDED
```

개찰 요약이 유찰이나 재입찰을 명시하면 `UNSUCCESSFUL` 또는 `REBID`가 된다. 이 상태들은 최종 낙찰을 기다리는 일반 경로와 다르다.

개찰 요약은 “결과 실행이 존재하고 개찰이 어디까지 진행됐는가”를 답한다. 최종 낙찰 원천은 “최종 낙찰자가 공식 등록됐는가”를 답한다.

따라서 다음은 모두 서로 다른 사실이다.

- 개찰 요약 0건: 아직 결과 실행을 발견하지 못함.
- 개찰 요약 행 존재, 최종 낙찰 0건: 개찰은 확인했지만 낙찰자는 아직 없음.
- 유찰 행 존재: 최종 낙찰 대기가 아니라 유찰 결과가 확인됨.
- 재입찰 행 존재: 다음 회차를 별도 결과 실행으로 추적해야 함.

detail target 선택도 이 의미를 따른다.

- 열린 결과: 참여업체, 업무별 최종 낙찰, 업무별 복수예비가격을 확인한다.
- 유찰 결과: 참여업체, 유찰 상세, 재입찰 상세, 복수예비가격을 확인하며 최종 낙찰은 생략한다.
- 이미 정상 `HAS_ROWS` 또는 `NO_ROWS`로 관측한 실행별 원천은 다시 target으로 만들지 않는다.
- 최종 상태인 `AWARDED`, `UNSUCCESSFUL`, `REBID`는 불필요한 최종 낙찰 재조회를 만들지 않는다.

## 재확인 일정과 종료

Pipeline은 다음 확인 시각을 계산하지 않는다. Backend는 계획 개찰시각 또는 실제 개찰시각에 고정된 slot을 만들고, 실행이 늦어져도 “지금부터 N분 뒤”로 계속 밀리지 않게 한다.

현재 기본 개찰 확인 slot은 다음과 같다.

| 기준 개찰시각 이후 | 간격 |
|---|---|
| 10분부터 2시간까지 | 10분 |
| 2시간 이후부터 3일까지 | 1시간 |
| 3일 이후부터 7일까지 | 6시간 |
| 7일 이후부터 30일까지 | 1일 |

마지막 개찰 slot 뒤에도 결과가 없으면 `OPENING_RESULT` 재확인 상태는 `EXHAUSTED`가 된다.

개찰 뒤 최종 낙찰을 기다리는 `FINAL_AWARD` 단계는 실제 개찰시각 하루 뒤부터 하루 간격으로 최대 90일까지 확인한다. 최종 낙찰이 확인되면 `COMPLETED`, 기한 안에 확인되지 않으면 `EXHAUSTED`다.

`EXHAUSTED`는 외부 호출 실패가 아니다. 구성된 자동 확인 기한을 다 썼다는 운영 상태다. 이후 수동 Backfill이나 더 늦은 공식 원문을 거부한다는 뜻도 아니다.

재입찰이 발견되면 새 실행의 개찰시각을 기준으로 다음 개찰 확인 lifecycle이 필요하다. 기존 회차와 새 회차의 상태를 하나로 합치지 않는다.

## 정상 0건과 실패를 구분한다

Backend는 나라장터 성공 응답의 정확한 빈 배열과 공식 `resultCode=03`을 정상 `NO_ROWS`로 처리한다. 단, `resultCode=03`인데 양수 `totalCount`나 비어 있지 않은 item이 있으면 계약 오류다.

| 상황 | 저장 의미 | operation 영향 |
|---|---|---|
| 정상 빈 응답 | target `NO_DATA`, source `NO_ROWS` | 정상 업무 근거 |
| 일부 item 파싱 실패 | 정상 item 보존, 실패 evidence 저장 | 부분 실패 가능 |
| 응답 envelope·pagination 오류 | Job `FAILED` | 실패 근거 |
| 나라장터 최종 호출 실패 | target `EXTERNAL_FAILED` | 실패 근거 |
| Backend 접수 실패 | 전송 재시도 | 나라장터 실패로 바꾸지 않음 |
| target 공고 삭제 | `NOTICE_DELETED` | pending을 끝내는 terminal outcome |

정상 0건은 “이번 원천에 행이 없다”는 업무 관측이다. 호출 실패는 행이 있는지 확인하지 못한 기술 결과다. 둘을 같은 빈 목록으로 표시하면 재확인 lifecycle과 공개 상태가 잘못 바뀐다.

과거 정상 결과가 있는데 현재 전체 시도가 실패하면 사용자 결과는 과거 값을 유지하면서 stale failure 사실을 함께 노출할 수 있다. 성공 이력이 전혀 없는 전체 실패는 “결과 없음”이 아니라 미평가 실패다.

## 분류별 수집 근거와 실패 귀속

분류 상태는 공고 전체 상태를 복사해서 만들지 않는다. 최신 유효 Collection Run에서 현재
분류에 적용되는 요청, 성공, 정상 0건, 저장 결과, OPEN 실패 근거를 조합한다.

- exact 분류가 확인된 실패는 해당 `bidClsfcNo`에만 적용한다.
- 공고 전체 요청임이 operation, request scope와 target 구조로 증명된 실패만 전체 분류에
  적용한다.
- target 없는 Window 실패는 원문 공고번호·차수와 업무유형이 실제 부모 공고와 일치할
  때만 그 공고와 분류에 귀속한다.
- direct target과 공고가 같고 분류·회차만 모순되면 target 소유권은 유지하되 모순된 raw
  분류·회차 후보는 저장하지 않는다.
- 원문의 공고가 direct target 공고와 다르면 failure의 target, 공고, 결과, 분류, 회차
  귀속을 모두 비운다. 이 실패는 어느 공고나 분류의 화면 상태에도 다시 붙이지 않는다.
- 과거 Run, `RESOLVED` 실패, 삭제된 payload·state·result는 현재 상태 근거에서 제외한다.

실패의 `bid_clsfc_no`와 `rbid_no`는 nullable 보조 identity다. 기존 실패와 공고 전체 실패를
추정값으로 backfill하지 않는다. 이 규칙으로 한 분류의 실패가 형제 분류에 전파되는 것을
막으면서, 실제 공고 전체 실패는 전체 경고로 보존한다.

## Readiness와 operation 상태

summary와 detail은 각각 target 합계와 Job 합계를 검산한다.

```text
selected target
= pending + source received + no data + external failed + notice deleted

source payload
= pending Job + terminal Job
```

detail marker가 있어야 final readiness가 완료될 수 있다. detail target이 0건이어도 0건 marker가 필요하다.

expected page 불변식 위반, pending target 또는 pending Job이 하나라도 있으면 complete를 거부한다. Job의 `FAILED`는 terminal이므로 기다림은 끝내지만 실패 근거로 최종 상태에 반영한다.

최종 상태는 다음처럼 결정된다.

- 실패 근거가 없음: `COMPLETED`
- 정상 업무 근거와 실패 근거가 함께 있음: `PARTIALLY_FAILED`
- 정상 업무 근거 없이 실패 근거만 있음: `FAILED`

Airflow readiness는 중간 관찰이고 Backend complete transaction이 최종 권위다. complete 뒤 응답만 유실된 재시도는 저장된 terminal 상태와 동일한 결과를 반환해야 한다.

## 설정과 원천 계약의 경계

- 일정 표는 Backend 기본 설정값이다. 실제 실행 일정은 배포 환경의 override와 함께 확인한다.
- 문서는 현재 12개 source operation 계약을 기준으로 한다. 나라장터가 응답 필드를 바꾸면 원문은 보존되지만 parser 실패가 늘 수 있다.
- 최종 계약·화면 표시의 의미는 도메인 문서가 소유하고, 이 문서는 수집 실행의 완료 조건만 설명한다.

## 관련 문서

- [금액과 개찰·낙찰 결과](../../domain/bid/amounts-and-results.md)
- [Source payload 처리](source-payload-processing.md)
- [Source payload 복구와 readiness](recovery-and-readiness.md)
- [공고 보강 수집 operation](enrichment-operations.md)
- [Window Collection Run 결정](../../decisions/ADR-0005-window-collection-run-pattern.md)

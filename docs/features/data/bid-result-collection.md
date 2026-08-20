# 개찰·낙찰 결과 수집

## 1. 목적

Mate는 공고가 게시된 사실만 저장하지 않고 개찰 이후의 결과도 축적한다.

- 개찰 진행 상태
- 입찰분류별 개찰 결과
- 전체 참여업체와 순위
- 최종 낙찰자와 낙찰금액
- 유찰과 재입찰
- 복수예비가격과 추첨 결과

이 데이터는 공고 상세 화면에 현재 결과를 보여주는 데 사용한다. 장기적으로는 업체별
투찰 성향, 지역·업종별 경쟁도와 낙찰가 분석의 근거가 된다.

개찰 결과와 최종 낙찰자는 항상 동시에 공개되지 않는다. 개찰이 끝났지만 최종 낙찰자가
아직 없는 상태도 정상이다. 따라서 한 번의 긴 실행이 최종 낙찰 공개까지 기다리지 않고,
Backend가 다음 확인 시각을 계산하고 새 실행이 다시 확인한다.

## 2. 하나의 Operation과 여러 원천

Collection Run의 operation과 공통 Processing Job payload type은 `BID_RESULT` 하나를
사용한다. 실제 나라장터 API와 정규화 정책은 Source Payload의 `sourceOperation`으로
구분한다.

| 목적 | 업무별 원천 |
|---|---|
| 개찰 결과 요약 | 물품, 공사, 용역 3개 operation |
| 전체 참여업체 순위 | 공통 참여업체 operation |
| 최종 낙찰자 | 물품, 공사, 용역 3개 operation |
| 유찰 상세 | 공통 유찰 operation |
| 재입찰 상세 | 공통 재입찰 operation |
| 복수예비가격 | 물품, 공사, 용역 3개 operation |

총 12개 원천을 operation 12개로 분리하지 않는 이유는 운영자가 완료 여부를 확인하려는
업무 단위가 "이번 개찰·낙찰 결과 수집" 하나이기 때문이다. 원천별 parser와 저장 정책은
`sourceOperation`으로 분리하고, 실행 상태와 완료 판단은 `BID_RESULT`로 집계한다.

### 2.1 원문 item container

나라장터 개찰 결과의 공식 JSON 응답은 `response.body.items`가 바로 배열인 형태다.
Backend는 이 공식 배열과 기존 문서의 `response.body.items.item` 배열 또는 단건 객체를
같은 판독 규칙으로 지원한다. 배열 원소의 순서와 index, 원문 JSON은 변경하지 않는다.

`items` 또는 `items.item`이 scalar인 경우와 direct `items` 객체를 단건 item으로 추측하는
동작은 지원하지 않는다. 잘못된 container도 원문은 먼저 보존하되 접수 item 수는 0으로
기록하고, 비동기 parser가 envelope 실패를 확정한다.

## 3. 결과 식별 단위

한 공고에는 입찰분류가 여러 개 있을 수 있고 같은 입찰분류가 재입찰될 수 있다. 공고마다
대표 결과 한 건만 고르면 이력이 손실된다.

```text
나라장터 원천 결과 식별자
= bidNtceNo + bidNtceOrd + bidClsfcNo + rbidNo

Backend 저장 단위
= bid_notice_id + bid_clsfc_no + rbid_no
```

Snapshot target은 Mate의 공고 한 행을 기준으로 만든다. 개찰 요약을 조회한 뒤 발견한 모든
입찰분류와 재입찰 회차를 세부 target으로 확장한다. Pipeline은 여러 결과를 하나로
축약하지 않고, Backend가 결과 실행별로 정규화한다.

## 4. 두 가지 실행 경로

### 4.1 정기 재확인

`mate-bid-result-sync` DAG는 5분마다 실행한다.

```text
5분 schedule
-> Backend가 nextCheckAt이 지난 공고를 최대 100건 선택
-> Collection Run과 immutable target snapshot을 한 transaction에서 생성
-> 공고 target별 개찰 요약과 필요한 세부 API 호출
-> 원문을 Backend Source Payload로 전달
-> summary readiness 확인
-> detail target snapshot 생성
-> 미처리 detail target 조회와 수집
-> final readiness 확인
-> operation complete
```

Pipeline은 확인 주기를 계산하지 않는다. Backend가 공고의 결과 상태와 경과 시간으로
`nextCheckAt`을 계산하고, Pipeline은 이번 실행에 확정된 target만 처리한다. 이렇게 하면
Airflow는 실행 순서와 외부 호출에 집중하고 도메인 상태 전이는 Backend에 남는다.

대상이 0건인 Run도 정상이다. 나라장터를 호출하지 않고 두 단계의 빈 Snapshot을 확정한 뒤
완료한다.

### 4.2 수동 Backfill

`mate-bid-result-backfill` DAG는 schedule이 없는 운영자 실행용 DAG다. 한 DagRun의 조회
범위는 최대 1일로 제한한다.

```text
운영자가 시작·종료 시각 입력
-> 공사·물품·용역 개찰 요약 Window 첫 page 수집
-> 첫 page 원문 보존 후 pagination 계산
-> 나머지 page 동적 확장
-> summary readiness 확인
-> Backend가 원문에서 detail target snapshot 생성
-> unresolved target을 keyset 방식으로 모두 조회
-> target별 세부 결과 수집
-> final readiness와 complete
```

긴 과거 기간은 여러 DagRun으로 나눈다. 상세 target은 한 Run에서 최대 100건으로 제한하며,
100건을 넘는 결과를 일부만 잘라 정상 완료하지 않는다. 범위를 더 작게 나누어 다시
실행해야 한다.

## 5. 두 단계 Snapshot과 Readiness

개찰 결과 수집은 요약 원문이 세부 대상의 출발점이다. 그래서 완료 판단도 두 단계다.

### Summary 단계

- 정기 실행은 Backend가 선택한 공고 target 수를 기준으로 한다.
- Backfill은 공사·물품·용역의 전체 page 수와 실제 Source Payload 수를 대조한다.
- target 결과와 Processing Job이 terminal인지 확인한다.
- Summary가 끝나기 전에는 detail target을 확정하지 않는다.

### Detail 단계

- Backend가 Summary 원문으로 immutable detail target snapshot을 만든다.
- Pipeline은 `targetId` keyset pagination으로 unresolved target을 모두 가져온다.
- 각 target의 성공 원문 또는 최종 외부 실패가 연결되어야 한다.
- 원문 Processing Job까지 terminal이어야 `readyToComplete=true`가 된다.

Readiness는 조회 시점의 snapshot이다. 상태를 바꾸지 않는다. 최종 권위는 Backend의
complete transaction이며, complete 시점에 target과 Job 상태를 다시 검산한다.

## 6. 나라장터 호출과 Airflow 자원

나라장터 HTTP Task는 공용 `nara_api` Pool을 사용한다. 한 DagRun이 많은 동적 Task를
만들더라도 다른 수집 DAG가 호출 슬롯을 전부 잃지 않게 한다.

- 나라장터 Task 재시도: 3회, 최초 실행을 포함해 최대 4회
- retry delay: 1분부터 지수 backoff, 최대 4분
- readiness Sensor: `reschedule` mode, 60초 간격, 최대 30분
- 정기 DAG와 Backfill DAG: 각각 `max_active_runs=1`

Sensor는 대기 중 worker를 반납한다. 외부 API 호출 Task는 Pool로 제한하고, Backend의
비동기 정규화 대기는 worker를 점유하지 않는 구조다.

원문 JSON은 XCom에 넣지 않는다. 나라장터 조회와 Backend 전달을 같은 Task에서 수행하고,
다음 Task가 실제로 사용하는 작은 실행 정보만 XCom으로 전달한다. 상세 target Task도
성공 결과를 XCom에 저장하지 않는다.

## 7. 멱등성과 재시도

같은 논리 호출은 공고, 결과 실행, 원천 operation과 page를 포함한 canonical
`requestKey`를 사용한다. Backend 응답만 유실되어 Airflow가 다시 전송해도 같은 원문과
Job을 중복 생성하지 않는다.

```text
정기 Summary
= Run target + sourceOperation + pageNo

결과 실행 Detail
= Run target + bidClsfcNo + rbidNo + sourceOperation + pageNo

Backfill Window
= Run + businessType + sourceOperation + window + pageNo
```

한 target의 여러 page는 Task 안에서 순서대로 처리한다. 첫 page의 `totalCount`로 page 수를
결정하고 page 사이의 `totalCount`가 달라지면 계약 오류로 실패한다.

## 8. 정상 0건과 실패

정상 0건은 기술 실패가 아니다.

- 최종 낙찰자 0건: 현재 결과를 `AWARD_PENDING`으로 저장하고 다음 확인을 예약한다.
- 유찰 실행에 복수예비가격 0건: 정상적인 업무 결과일 수 있다.
- 나라장터의 공식 데이터 없음 응답: 원문을 보존하고 Backend가 상태를 판단한다.

외부 호출 실패와 Backend 접수 실패도 구분한다.

```text
나라장터 최종 실패
-> 해당 target에 외부 실패 결과 보고

나라장터 성공 + Backend 접수 실패
-> Backend 전송 재시도
-> 나라장터 실패로 기록하지 않음
```

일부 target이나 item만 실패하면 정상 결과는 보존하고 operation은
`PARTIALLY_FAILED`가 될 수 있다. 모든 대상이 실패한 경우에는 `FAILED`가 된다. 이미
complete commit이 끝났지만 응답만 유실된 경우 failure 보완 호출이 기존 terminal 결과를
돌려주면 Pipeline은 Backend의 최종 상태를 따른다.

## 9. 재확인 정책

Backend는 결과 상태와 시간을 분리해 관리한다.

```text
resultStatus
= NOT_PUBLISHED | OPENED | AWARD_PENDING | AWARDED | UNSUCCESSFUL | REBID

recheckStatus
= ACTIVE | EXHAUSTED | COMPLETED
```

개찰 결과 미공개 상태는 개찰 예정 시각 이후 다음 간격으로 확인한다.

| 경과 시간 | 다음 확인 간격 |
|---|---|
| 첫 확인 | 10분 후 |
| 10분 이후부터 2시간 | 10분 |
| 2시간 초과부터 3일 | 1시간 |
| 4일차부터 7일 | 6시간 |
| 8일차부터 30일 | 1일 |
| 30일 초과 | `EXHAUSTED` |

개찰 완료 후 최종 낙찰자를 기다리는 동안에는 하루 간격으로 최대 90일까지 확인한다.
최종 낙찰이 공개되면 `AWARDED + COMPLETED`, 취소와 확정 유찰은 재확인 종료, 재입찰은
새 개찰시각을 기준으로 재확인을 예약한다.

`EXHAUSTED`는 외부 호출 실패가 아니다. 정해진 자동 확인 기간을 모두 사용했지만 결과가
아직 공개되지 않은 운영 상태다.

## 10. 책임 경계

| 책임 | Airflow | Backend |
|---|---|---|
| schedule과 수동 Backfill | 담당 | 담당하지 않음 |
| due target 선택 | 담당하지 않음 | `nextCheckAt` 기준으로 원자적 선택 |
| 나라장터 호출과 pagination | 담당 | 담당하지 않음 |
| 원문 JSON | 전달 | Source Payload로 보존 |
| target Snapshot | 응답을 실행 | 생성·잠금·결과 연결 |
| 결과 상태와 최신성 | 판단하지 않음 | 원문을 기준으로 정규화 |
| 재확인 간격과 종료 | 따름 | 계산하고 저장 |
| 완료 판단 | readiness 호출 | authoritative 집계와 complete 재검사 |

Airflow는 나라장터 응답의 상태값을 다음 API를 선택하는 라우팅 신호로 사용할 수 있다.
하지만 사용자에게 보여줄 최종 상태, 결과 최신성, 부분 실패 여부를 확정하지 않는다.

## 11. 관련 문서

- [Airflow 데이터 파이프라인](../../architecture/data-pipeline-airflow.md)
- [나라장터 원본 처리 Job 아키텍처](../../architecture/nara-source-payload-processing-jobs.md)
- [Source Payload 정책](../../architecture/source-payload-policy.md)
- [Window 기반 보강 수집과 Collection Run](../../decisions/ADR-0005-window-collection-run-pattern.md)
- [Backend 비동기 Source Payload 처리 Job](../../decisions/ADR-0006-backend-owned-async-source-payload-processing.md)

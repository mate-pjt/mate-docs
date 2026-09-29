# 공고 보강 수집 operation

> 이 문서는 현재 `mate-pipelines`와 `mate-backend`가 공고 목록, 면허제한, 참가가능지역, 기초금액, 구매품목을 수집할 때 지키는 실행 계약을 설명한다. 사용자에게 보이는 값의 의미는 각 도메인 문서를 따른다.

## 먼저 이해할 용어

| 용어 | 뜻 |
|---|---|
| Collection Run | 한 번의 수집 범위와 그 안의 operation을 묶는 실행 단위 |
| operation | `BID_NOTICE_LIST`, `LICENSE_LIMIT`처럼 독립적으로 완료 여부를 판단하는 업무 단위 |
| Window | 입력·변경 시각 범위로 나라장터 목록을 조회하는 방식 |
| target snapshot | Backend가 이번 Run에서 반드시 확인할 공고를 고정한 목록 |
| Source Payload | 나라장터 응답과 요청 조건을 보존한 원문 |
| Processing Job | 원문을 Backend 도메인 데이터로 비동기 변환하는 작업 |
| current publication | 마지막 정상 전체 결과. 새 시도 실패와 별개로 사용자 조회에 계속 사용될 수 있음 |

Airflow의 HTTP 성공은 정규화 완료가 아니다.

```text
나라장터 응답
-> Backend에 원문과 Processing Job 접수
-> commit 뒤 worker가 원문 처리
-> readiness가 terminal Job과 target 결과를 검산
-> operation complete가 현재 결과를 확정
```

같은 논리 요청은 `requestKey`로 멱등 처리한다. 재시도 때문에 같은 원문이 두 번 전달되어도 새 업무 결과를 중복 생성하지 않는 것이 계약이다.

## 현재 실행 지형

정기 공고 보강 DAG는 `nara_bid_notice_enrichment_sync`이며 30분마다 실행된다.

한 Run에 다음 네 operation을 등록한다.

```text
BID_NOTICE_LIST
LICENSE_LIMIT
PARTICIPATION_REGION
PURCHASE_ITEM
```

정기 보강에서는 기초금액의 공개 시점과 재확인 주기가 달라 같은 Run에 넣지 않는다. 별도의 Window, 자동 재확인, 수동 복구 DAG가 모두 `BASE_AMOUNT` operation을 사용한다.

관리자의 명시적인 범위 요청은 별도 진입이다. `LIST_WITH_DETAILS` 목적에서는 목록 처리 뒤 같은 Run의
공고를 기준으로 기존 상세 operation을 연결한다. 정기 보강 일정을 바꾸거나 새로운 정규화기를 만드는 방식은 아니다.
목록 인증과 상세 처리 결과, 실제 값의 공개 여부는 각각 판단한다.

```mermaid
flowchart TD
    W["30분 Window"] --> N["BID_NOTICE_LIST"]
    N --> L["LICENSE_LIMIT"]
    N --> R["PARTICIPATION_REGION"]
    N --> P["PURCHASE_ITEM target snapshot"]
    BW["5분 기초금액 Window"] --> B["BASE_AMOUNT"]
    BR["5분 자동 재확인"] --> BT["BASE_AMOUNT target snapshot"]
    BM["수동 복구 요청"] --> BS["BASE_AMOUNT 단건 target"]
```

화살표는 데이터 의존성을 뜻한다. 면허제한과 참가가능지역은 서로 기다리지 않지만 둘 다 공고 목록 완료 뒤 시작한다.

## 1. 공고 목록이 실행의 기준을 만든다

공고 목록은 공사·물품·용역별로 등록시각과 변경시각 Window를 조회한다. 첫 페이지를 Backend에 보존한 뒤 `totalCount`로 나머지 페이지를 동적 확장한다.

Backend가 원문을 처리하면 공고 현재값뿐 아니라 `nara_collection_run_notices`에 이번 Run에서 발견한 공고가 연결된다. 뒤 operation은 이 연결을 “이번 실행의 공고 집합”으로 사용한다.

모든 페이지가 전달됐다고 바로 완료하지 않는다.

```text
페이지 전달 완료
-> BID_NOTICE_LIST readiness 대기
-> pending Job 0, failed Job 0, readyToComplete=true
-> operation complete
```

목록 operation의 완료 결과에 공고가 0건이면 면허제한과 참가가능지역의 외부 호출은 건너뛴다. 그래도 각 operation의 readiness와 complete를 거쳐 정상 무작업 결과를 명시한다.

## 2. 면허제한 operation

정기 보강에서는 등록시각 Window로 면허제한 원천을 페이지 수집한다. 원천은 여러 업무 유형을 한 응답에 포함할 수 있으므로 공고번호와 차수로 이번 Run 공고에 연결한다.

Backend는 원문 item을 바로 공개 결과로 사용하지 않는다. operation complete에서 Run 공고별 증거를 모아 마지막 정상 publication을 확정한다.

| 이번 실행의 증거 | 공고별 의미 |
|---|---|
| 정상 행 존재 | `HAS_ROWS` publication으로 교체 |
| 정상 전체 범위에서 행 없음 | `NO_ROWS` publication으로 교체 |
| 호출·파싱·정합성 실패 | 현재 시도는 실패, 이전 정상 publication은 유지 |

별도의 `nara_bid_notice_license_limit_target_sync`도 있다. 이 DAG는 Backend가 최근·실패·열린 공고 같은 조건으로 반환한 공고를 단건 조회하는 복구 경로다. 정기 Window의 Run 공고 전체를 다시 만드는 경로와 목적이 다르다.

## 3. 참가가능지역 operation

참가가능지역도 공고 목록 완료 뒤 등록시각 Window를 페이지 수집한다. Backend는 원문 지역명을 보존하고 지역 이름 색인으로 내부 지역을 연결한다.

`NO_ROWS`는 “지역 제한 없음”이라는 업무 사실이므로 빈 HTTP 응답만 보고 Airflow가 쓰지 않는다. Backend complete가 이번 Run 공고, 모든 원문 Job, item 실패를 함께 검산한 뒤 확정한다.

지역 이름을 매칭하지 못한 행과 원문 처리 실패도 구분한다.

- 매칭 실패: 원문 행은 존재하지만 `region_id`를 안전하게 정하지 못한 상태다.
- 처리 실패: 이번 수집 결과 자체를 정상 publication으로 확정할 수 없는 상태다.
- 정상 0건: 완전한 수집 증거가 있고 참가가능지역 행이 없다고 확인한 상태다.

사용자 검색은 마지막 정상 publication을 읽는다. 새 시도가 실패했다고 이전의 지역 제한 목록이나 “제한 없음” 결과를 지우지 않는다.

## 4. 기초금액 operation

기초금액은 공사·물품·용역별 공식 API를 사용하지만 operation은 `BASE_AMOUNT` 하나다. 공사는 A값 적용 여부와 구성항목도 함께 다룬다.

현재 세 실행 경로가 있다.

아래 표는 기존 정기·수동 경로다. Backend 소유 범위 요청은 이들의 단건 수집·처리 계약을 재사용하되,
최초 조회 대상을 별도로 선정한다.

| 경로 | 대상 결정 | 현재 주기 |
|---|---|---|
| `mate-base-amount-window` | 입력시각 Window | 5분, 5분 overlap |
| `mate-base-amount-recheck` | Backend due target snapshot | 5분 stagger, 최대 100건 |
| `mate-base-amount-manual` | 관리자 요청을 claim한 단건 target | 5분 stagger, 최대 4 Run |

### Window와 단건 snapshot은 증명력이 다르다

Window 응답은 해당 시간에 발표된 값을 발견하는 수단이다. 한 공고의 전체 분류 집합을 조회한 것이 아니므로, 값이 없거나 특정 분류가 보이지 않았다는 이유로 기존 값을 삭제하지 않는다.

단건 응답은 공고 하나를 완전히 확인하려는 요청이다. 정상 완료된 단건만 `lastCompleteSnapshotAt` 증거를 갱신하고, 물품·용역의 분류 집합을 교체할 수 있다.

```text
Window에서 0건
-> 이번 시간 범위에 새 값이 없었음
-> 특정 공고의 미공개를 증명하지 않음

단건에서 정상 0건
-> 그 공고를 완전 조회했으나 공식 행이 없었음
-> 재확인 lifecycle과 complete snapshot 증거를 갱신
```

자동 재확인은 Backend가 due 상태를 잠그고 Run, target 유형, 당시 `nextCheckAt`, canonical requestKey를 한 transaction에서 저장한다. Pipeline은 반환된 snapshot만 호출한다.

한 공고에 기초금액과 A값 재확인이 동시에 필요하면 `BASE_AMOUNT`와 `A_VALUE`라는 서로 다른 target 유형이 함께 선택될 수 있다.

### 최초 범위 수집과 재확인은 다르다

범위 요청에서 처음 상세를 읽는 `INITIAL` 대상은 이번 Run에 연결된 공고로 고정한다.
선정 시각을 기록하되, 자동 재확인 시각이 도래한 것처럼 `nextCheckAt`을 만들어 넣지 않는다.
기존 `RECHECK`는 실제 예약 시각과 재확인 정책을 그대로 사용한다.

기초금액의 실제 처리가 끝난 뒤 A값 적용 상태를 확인하고 A값 대상을 선정한다.
적용 여부를 판단할 수 없는 공고를 정상 제외나 0원으로 처리하지 않는다.
선정 결과가 0건인 경우에도 명시적인 snapshot 근거를 남겨 아직 선정하지 않은 상태와 구분한다.
개찰·낙찰의 최초 요약 수집 역시 기존 재확인 예약과 구분하고, 후속 상세 대상은 기존 discovery 경로로 만든다.

정상 조회에서 아직 공개되지 않은 값은 기존 미공개·재확인 정책으로 이어진다.
외부 호출 실패나 처리 실패는 공개값 부재와 다른 사실이며, 이전 정상 값을 지우지 않는다.

### 늦게 공개된 기초금액

재확인 기한이 끝난 `RECHECK_EXHAUSTED`는 “공식 값이 없다고 영구 확정”한 상태가 아니다. 자동 확인을 더 예약하지 않는 운영 상태다.

나중의 Window, 수동 요청 또는 다른 정상 원문에서 활성 공식 값이 발견되면 Backend는 현재 상태를 `PUBLISHED`로 올리고 종료 사유를 지운다. 늦게 도착한 과거 정상 0건 Job은 더 최신 lifecycle을 뒤로 되돌리지 않는다.

### 정상 0건, 실패, 현재 공개값

세 신호를 하나로 합치지 않는다.

| 신호 | 뜻 | 공개값 처리 |
|---|---|---|
| 활성 공식 값 존재 | 현재 공개된 기초금액 | `PROVIDED`, 값 유지 |
| 최신 complete 단건에서 정상 0건 | 원천이 값을 제공하지 않음을 확인 | 값이 없을 때 `SOURCE_NOT_PROVIDED` |
| 호출·item·Job 실패 | 이번 확인을 신뢰할 수 없음 | 이전 공식 값과 complete 증거를 삭제하지 않음 |

분류가 complete snapshot 뒤에 새로 관찰됐다면 그 이전 snapshot은 해당 분류의 부재를 증명하지 못한다. 이 경우 값이 없더라도 `NOT_EVALUATED`다.

기술 실패는 별도 상태로 backoff한다. 정상 값 또는 정상 0건을 관찰했을 때만 해당 target의 연속 실패 상태를 초기화한다.

## 5. 구매품목 operation

구매품목은 물품·용역 공고에만 적용한다. 공고 목록이 완료되면 Backend가 이번 Run 공고에서 대상 snapshot을 만들고 operation을 `RUNNING`으로 전환한다.

처리는 두 단계다.

```text
물품·용역 Window 원문 수집
-> 모든 Window Job terminal 확인
-> snapshot 중 아직 해결되지 않은 공고 조회
-> 공고번호 단건 조회
-> 최종 readiness
-> whole-set reconciliation과 complete
```

Window는 빠르게 많은 품목을 채운다. 그래도 Window에서 발견되지 않은 snapshot 공고를 누락으로 확정하지 않고 단건 조회로 보완한다.

각 target outcome은 성공 원문, 외부 최종 실패, 공고 삭제 중 하나로 종료된다. 정상 원문 안의 item 실패도 별도 근거로 남는다. complete는 target, 연결된 원문 페이지, Job 상태, staging 결과를 다시 검산한다.

### 수집 중에도 조회를 멈추지 않는다

snapshot은 “이번 실행이 처리할 공고 집합”만 고정한다. 사용자 조회용 구매품목 목록을 수집 시작 시 비우거나 잠그지 않는다.

새 페이지는 staging과 target에 연결되고, whole-set reconciliation이 끝나는 짧은 transaction에서만 현재 item 집합과 publication을 교체한다. PostgreSQL 조회는 그동안 마지막 commit된 정상 publication을 계속 읽는다.

따라서 동시 실행의 원칙은 다음과 같다.

- 수집이 진행 중이어도 공개 조회는 이전 정상 결과를 반환한다.
- 실패한 새 target은 기존 정상 품목을 지우지 않고 `FETCH_FAILED` 시도를 남긴다.
- 더 최신 source version의 target이 먼저 적용됐다면 늦은 target은 `SUPERSEDED`로 끝난다.
- 삭제된 공고 target은 `NOTICE_DELETED`로 종료해 전체 Run을 영원히 pending으로 두지 않는다.

수동 구매품목 DAG는 schedule이 없고 한 요청을 claim해 같은 단건·target 계약을 사용한다. processing token이 Run, target, requestKey와 일치해야 성공이나 실패를 확정할 수 있다.

## 6. Readiness와 완료의 공통 원칙

`readyToComplete`는 성공을 뜻하지 않는다. 더 기다릴 비동기 작업이 없고 최종 판정을 내릴 수 있다는 뜻이다.

```text
pending Job 또는 미도착 target 존재
-> 기다림

terminal 실패 근거 존재
-> operation failure 또는 부분 실패 판단

모든 결과 도착, 모든 Job terminal
-> Backend complete transaction에서 다시 검산
```

Source Payload Job의 `FAILED`도 terminal이므로 단계 전환 자체는 가능할 수 있다. 최종 operation 상태는 정상 업무 근거와 실패 근거의 조합으로 `COMPLETED`, `PARTIALLY_FAILED`, `FAILED`가 된다.

Airflow가 중간 readiness를 통과했더라도 최종 권위는 Backend complete transaction이다. complete는 동시 도착이나 잘못된 집계로 불변식이 바뀌지 않았는지 다시 확인한다.

## 설정과 책임의 경계

- 실제 실행 일정과 제한값은 DAG·서비스의 기본 설정과 배포 환경의 schedule override·환경변수를 함께 확인한다.
- 면허제한 단건 DAG는 정기 보강 Run과 다른 복구 경로다. 두 경로의 운영 우선순위는 코드만으로 정하지 않는다.
- 사용자 조회의 세부 표시 문구는 이 문서가 아니라 도메인·API 문서의 상태 매핑을 따른다.

## 관련 문서

- [Source payload 처리](source-payload-processing.md)
- [Source payload 복구와 readiness](recovery-and-readiness.md)
- [참가가능지역](../../domain/bid/participation-region.md)
- [금액과 개찰·낙찰 결과](../../domain/bid/amounts-and-results.md)
- [Window Collection Run 결정](../../decisions/ADR-0005-window-collection-run-pattern.md)

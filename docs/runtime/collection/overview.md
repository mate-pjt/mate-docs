# 나라장터 수집 Runtime 개요

> 이 문서는 `mate-pipelines`와 `mate-backend`가 나라장터 원본을 수집하고 한 번의 실행을 닫는 현재 흐름을 설명한다.
> 원본별 파서와 worker 내부 알고리즘은 다루지 않고, 두 저장소 사이의 실행 계약에 집중한다.

## 먼저 보는 한 문장

Airflow가 실행 범위와 외부 API 호출을 조율하고, Backend가 원본과 처리 상태를 보존하며,
Airflow는 Backend의 비동기 처리가 끝난 것을 확인한 뒤에만 작업 완료를 요청한다.

```text
예약·수동·백필 실행
-> Collection Run과 Operation 확정
-> Window 또는 대상별 나라장터 조회
-> 페이지 원본을 Backend에 ingest
-> Backend 비동기 처리
-> Airflow readiness 대기
-> Operation 완료 또는 실패
-> Run 최종 상태 계산
```

## 이 문서의 범위

이 흐름은 Backend `Collection Run`을 사용하는 공고 목록·보강, 기초금액, 구매품목,
개찰·낙찰 결과 수집에 적용된다.

업종 마스터 동기화나 일부 독립 ingest DAG처럼 Collection Run 없이 동작하는 파이프라인은
이 문서의 종료 계약에 포함하지 않는다.

## 처음 나오는 Airflow 용어

- **Airflow**: 일정과 작업 의존관계를 실행하고 재시도를 관리하는 workflow orchestrator다.
- **DAG**: 실행할 Task와 선후관계를 그린 방향성 그래프다.
- **DagRun**: DAG를 한 번 실행한 기록이다. 예약, API 제출, 운영자 실행 모두 DagRun을 만들 수 있다.
- **Task**: window 계산, 한 페이지 수집, readiness 확인처럼 DAG 안에서 실행되는 한 단계다.
- **Sensor**: 조건이 충족될 때까지 주기적으로 확인하는 Task다. Mate의 readiness sensor는 대기 중 worker 자리를 계속 점유하지 않는 `reschedule` 방식을 쓴다.
- **Dynamic Task Mapping**: 실행 중 계산된 페이지나 대상 목록만큼 같은 Task를 펼치는 기능이다.
- **XCom**: Task 사이에 작은 제어값을 전달하는 기능이다. Mate는 원본 JSON 대신 run ID, page 수 같은 값만 전달한다.

수집 계약에서 함께 쓰는 용어는 다음과 같다.

- **Window**: 나라장터에 조회할 시작 시각과 종료 시각 범위다.
- **Collection Run**: 같은 목적과 범위를 공유하는 Backend의 한 번의 수집 실행 기록이다.
- **Operation**: Run 안의 이름 있는 작업이다. 예: `BID_NOTICE_LIST`, `LICENSE_LIMIT`.
- **Source Payload**: 나라장터에서 받은 한 페이지의 원본 응답과 그 요청 조건이다.
- **Ingest**: Source Payload를 Backend가 안전하게 접수하는 단계다.
- **Readiness**: Operation의 비동기 처리가 끝나 완료를 시도해도 되는지 보여 주는 조회 시점의 상태다.
- **Snapshot**: Operation 시작 시점에 이번 실행의 대상 집합을 고정한 기록이다.
- **멱등성**: 같은 논리 요청을 다시 실행해도 불필요한 중복 결과가 생기지 않는 성질이다.

## 시작점: 예약, 수동, 백필

같은 수집 계약으로 들어오더라도 시작 방식은 다르다.

| 시작 방식 | 현재 의미 | Collection Run이 생기는 시점 |
| --- | --- | --- |
| 예약 실행 | Airflow schedule이 정해진 간격에 DagRun을 만든다 | DAG가 결정한 window와 operation으로 Backend에 생성 요청 |
| 명시적 window 실행 | 운영자가 같은 DAG에 `window_start`, `window_end`를 준다 | DAG가 `BACKFILL` 등 지정 mode로 생성 요청 |
| 전용 백필 DAG | 제한된 과거 window를 다시 수집한다 | 백필 계획을 검증한 뒤 DAG가 생성 요청 |
| 관리자 수동 복구 | Backend가 공고 한 건의 요청과 Run을 만들고 Airflow DagRun을 제출하거나 대기 요청을 claim한다 | Airflow 실행보다 먼저 Backend에 존재 |
| 관리자 범위 요청 | Backend가 선택 기간·조회 종류와 수집 목적을 고정하고 실행 대상을 예약한다 | Airflow가 준비된 시도를 claim할 때 기존 요청에 연결해 생성 |

따라서 “수동 실행”은 단순히 Airflow UI에서 DAG를 누르는 경우만 뜻하지 않는다.
기초금액과 구매품목의 관리자 복구는 Backend가 업무 요청과 소유권을 먼저 만들고,
Airflow가 그 요청을 claim한 뒤 기존 `collectionRunId`를 이어서 사용한다.

예약 실행에서 `logical_date`는 window 계산의 기준이다.
명시적 window나 백필은 입력한 시작·종료를 검증한 뒤 같은 페이지 수집 경로로 합류한다.

### Backend가 소유하는 범위 요청

관리자가 날짜별 누락을 확인하고 재수집할 때는 요청 접수와 실제 실행을 구분한다.
Backend가 기간·업무 종류·등록/변경 기준·수집 목적을 고정하고 겹치는 예약과 실패 이력을 검사한다.
Airflow는 준비된 요청의 실행권을 claim한 뒤 그 계획만 수행한다. 요청 접수 응답은 수집 완료가 아니다.

범위 요청의 기본 목적은 `LIST_ONLY`다. `LIST_WITH_DETAILS`는 명시적 `FORCE` 선택으로 목록 뒤에
기존 면허·지역·기초금액/A값·해당 업무의 구매품목·개찰낙찰 수집을 연결한다.
`FORCE`도 진행 중 예약이나 실패 상한을 우회하지 않는다.

원문 접수와 업무 반영은 시도·실행권·세대가 일치하는지 검산한다. 실행권이 만료된 worker는
새 소유자의 결과를 덮어쓸 수 없다. 이는 이미 시작된 외부 HTTP 호출까지 취소한다는 보장은 아니다.
응답 유실 뒤에는 같은 요청과 원문 접수 근거를 조회하며, 불완전한 근거를 임의로 성공이나 재호출 허가로 바꾸지 않는다.

기존 DAG에 날짜만 주는 legacy 수동 진입과 이 범위 요청은 다르다.
전체 기간 수집에는 Backend가 만든 범위 요청 경로를 사용한다. 기존 legacy 첫 날짜·첫 페이지 경로를
전체 백필이라고 해석하지 않는다. 신규 범위 실행과 Backend dispatch는 명시적인 활성화가 필요하다.

## Collection Run을 여는 이유

Airflow는 Backend에 다음 값을 보내 Run을 만든다.

- 같은 논리 실행을 식별하는 `collectionRunKey`
- `INCREMENTAL`, `BACKFILL`, `MANUAL_REPAIR` 같은 수집 mode
- `windowStart`, `windowEnd`
- 이번 Run에 등록할 operation 목록

같은 `collectionRunKey`를 다시 보내면 Backend는 기존 Run을 반환한다.
Airflow의 HTTP 재시도가 같은 실행을 새로 만들지 않게 하기 위한 계약이다.

Run을 만들 때 operation은 `PENDING`으로 등록된다.
현재 등록 가능한 operation은 다음 여섯 가지다.

| Operation | 수집 대상의 기준 | 수집 모양 |
| --- | --- | --- |
| `BID_NOTICE_LIST` | window 안에서 등록·변경된 공고 | 업무 종류와 조회 종류별 페이지 |
| `LICENSE_LIMIT` | 같은 Run의 기준 공고 | window 페이지, Run 밖 item은 업무 반영 범위에서 제외 |
| `PARTICIPATION_REGION` | 같은 Run의 기준 공고 | window 페이지, Run 밖 item은 업무 반영 범위에서 제외 |
| `PURCHASE_ITEM` | 같은 Run의 물품·용역 공고로 만든 target snapshot | window 페이지 후 미해결 target 단건 보완 |
| `BASE_AMOUNT` | 업무 종류와 window 또는 관리자 수동 대상 | window 페이지 또는 한 공고 직접 조회 |
| `BID_RESULT` | 재확인 대상 snapshot 또는 백필 window | 요약 수집 후 상세 target snapshot |

Collection Run은 공통 실행 추적 경계다.
모든 operation이 같은 공고 집합을 정규화한다는 뜻은 아니다.

면허제한과 참가가능지역은 Run의 공고 목록이 대상 경계다.
구매품목과 개찰·낙찰 결과는 operation 전용 snapshot이 대상 경계를 닫는다.
기초금액은 공개 시차가 있어 기존 활성 공고와도 연결될 수 있으므로 Run의 공고 목록만으로 제한하지 않는다.

## Window와 페이지 실행

정기 수집의 페이지 기반 operation은 첫 페이지를 먼저 조회한다.

1. Airflow가 window, 업무 종류, `pageNo=1`, `numOfRows`, Run ID를 작은 plan으로 만든다.
2. 나라장터 첫 페이지를 호출한다.
3. 받은 원본 페이지를 Backend에 전달한다.
4. 전달 후 원본의 `totalCount`를 읽어 나머지 페이지 plan을 만든다.
5. 2페이지 이상은 Dynamic Task Mapping으로 병렬 실행한다.
6. 첫 페이지와 나머지 mapped Task가 모두 끝나야 readiness로 이동한다.

원본 전달을 pagination 검증보다 먼저 하는 이유는 응답 구조가 이상해도 받은 증거를 잃지 않기 위해서다.
첫 페이지가 0건이어도 정상 원본을 Backend에 전달한다.

Airflow의 XCom에는 전체 Source Payload를 남기지 않는다.
첫 페이지 결과의 `pageNo`, `totalCount`, page plan 같은 제어값만 다음 Task로 전달하고,
원본 보존은 Backend API 경계에 맡긴다.

Backend 소유 범위 요청은 고정된 계획과 실행권을 유지하면서 제한된 작업 안에서 페이지를 순서대로 처리한다.
정기 수집의 Dynamic Task Mapping과 실행 모양은 다르지만, 모든 페이지의 원문·처리 결과를 확인한 뒤
완료한다는 원칙은 같다. 이미 접수한 페이지를 외부에서 무조건 다시 읽지 않는다.

## Source Payload ingest

각 페이지는 대체로 다음 식별 정보를 가진다.

- 원천과 나라장터 operation
- 수집 mode와 request scope
- window, 업무 종류, page 번호 같은 요청 조건
- 안정적인 `requestKey`
- 원본 `payloadJson`과 수집 시각
- Collection Run ID와 operation
- target 기반 요청이면 target ID와 직접 조회 key

Backend는 Run과 operation이 실제로 존재하고 새 원본을 받을 수 있는 상태인지 확인한다.
그다음 공통 Processing Job과 operation별 Source Payload를 한 DB transaction에 저장한다.

같은 `requestKey`가 다시 오면 기존 접수 결과를 반환한다.
Operation이 이미 terminal 상태라면 새로운 원본 접수를 허용하지 않는다.

중요한 경계는 다음과 같다.

```text
ingest HTTP 성공 = 원본과 처리 Job이 안전하게 접수됨
ingest HTTP 성공 != Mate 업무 데이터 반영 완료
```

## Backend 비동기 처리

신규 ingest transaction이 commit된 뒤 Backend가 작은 Job ID를 비동기 실행 경로에 제출한다.
Backend는 저장된 원본을 읽고 검증·정규화한 뒤 공고, 제한, 지역, 금액, 결과 같은 업무 데이터를 반영한다.

실행 신호가 유실되거나 Backend가 재시작되어도 DB에 남은 Job을 복구 경로가 다시 찾는다.
Worker의 선점, 재시도, token과 원본별 정규화 세부사항은 이 개요의 범위가 아니다.

Processing Job의 대표 상태는 다음과 같다.

- `RECEIVED`, `PROCESSING`, `RETRY_WAIT`: 아직 terminal이 아닌 상태
- `PROCESSED`: 정상 처리 또는 정상 0건 처리 완료
- `PARTIALLY_PROCESSED`: 일부 item 실패를 포함한 처리 완료
- `FAILED`: 페이지 처리의 최종 실패

## Readiness sensor

Airflow는 모든 페이지를 전달한 뒤 Backend의 operation readiness API를 Sensor로 확인한다.

Readiness는 다음 사실을 함께 반환한다.

- 접수된 Source Payload 수
- 아직 처리 중인 수와 처리 완료·부분 완료·실패 수
- 원본 item 수와 실패 item 수
- operation에 따라 target의 선택·도착·외부 호출 실패·미도착 수
- 완료를 시도해도 되는지를 나타내는 `readyToComplete`

`pendingPayloadCount > 0`이면 Sensor는 기다린다.
필수 Job에 최종 실패가 있거나 집계가 모순되면 성공 완료로 진행하지 않는다.
`readyToComplete=true`일 때만 complete API로 이동한다.

Readiness는 조회 시점의 snapshot일 뿐 최종 승인권이 아니다.
Backend는 complete transaction에서 pending Job, 실패, target 누락과 operation별 불변식을 다시 검사한다.

## 0건 공고 Run

새 공고가 없는 window도 정상 실행이다.

공고 목록은 첫 페이지의 정상 0건 Source Payload를 반드시 ingest하고,
그 Processing Job이 `PROCESSED`가 된 뒤 `BID_NOTICE_LIST`를 0건으로 완료한다.
원본 없이 “아마 0건”이라고 추정하지 않는다.

공고 목록 complete 결과의 `totalNoticeCount=0`이면 면허제한과 참가가능지역 Airflow branch는
나라장터 호출을 생략한다. 대상 공고가 없기 때문이다.

그렇더라도 두 operation은 사라지지 않는다.
Source Payload Job이 0개이고 Run 공고도 0개라는 일관된 readiness를 확인한 뒤,
각 operation의 complete API를 호출해 `total=0`, `fetched=0`으로 명시적으로 닫는다.

구매품목도 target snapshot이 0개면 업무별 window 호출을 건너뛸 수 있다.
최종 readiness와 complete는 여전히 operation의 대상 집합이 닫혔음을 확인한다.

## 완료와 실패

Operation complete는 “Airflow Task가 끝났다”는 단순 로그가 아니다.
모든 원본 처리와 operation별 대상 판단이 끝났으므로 Backend가 최종 상태를 계산해도 된다는 요청이다.

Backend는 operation을 `COMPLETED`, `PARTIALLY_FAILED`, `FAILED` 가운데 하나로 확정할 수 있다.
선행 실패로 진행할 수 없는 후속 operation은 `SKIPPED` 또는 `ABORTED`가 될 수 있다.

등록된 모든 operation이 terminal이 되면 Run 상태를 다시 계산한다.

- 모든 operation이 `COMPLETED`이면 Run은 `COMPLETED`
- 부분 실패가 있거나 성공한 operation과 실패한 operation이 함께 있으면 `PARTIALLY_FAILED`
- 성공한 operation 없이 직접 실패가 있으면 `FAILED`
- 하나라도 terminal이 아니면 계속 `RUNNING`

실패 endpoint를 갖춘 DAG finalizer는 확인된 필수 Task 실패를 Backend operation failure API로 전달한다.
Backend가 아직 끝나지 않은 operation을 실패로 닫을 때는 직접 후속 operation도 시작 전이면 `SKIPPED`,
이미 작업이 시작됐다면 `ABORTED`로 원자적으로 종료한다.
이미 terminal인 operation에 대한 중복 요청은 기존 결과를 반환하므로, 완료 결과를 실패로 덮어쓰지 않는다.

### 통합 공고 수집의 실패 판정과 통지

통합 공고 수집 DAG `nara_bid_notice_enrichment_sync`는 공고 목록, 면허제한, 참가가능지역, 구매품목의
종료를 다음 세 단계로 나눈다. 이 절의 Task 구성과 통지 복구 절차를 다른 DAG에 그대로 적용하지 않는다.

| 단계 | 확인하거나 수행하는 일 | 성공의 의미 |
| --- | --- | --- |
| 상태 관찰 `observe_*_operation` | 같은 DagRun의 필수 Task 상태, mapped 계획, 분기 기록과 완료 결과를 읽는다. | 관찰 Task가 성공해도 판정값은 `FAILED`, `UPSTREAM_FAILED`, `UNCONFIRMED`일 수 있다. |
| 실패 통지 | 확인된 직접 실패를 같은 `collectionRunId`와 operation에 전달한다. | `NOTIFIED`는 Backend terminal 응답을 확인했다는 뜻이며 수집 성공이 아니다. 통지가 필요 없으면 `NOT_REQUIRED`를 반환한다. |
| 최종 결과 확인 `assert_*_operation_result` | 수집 성공 판정과 통지 경로의 실제 종료 상태를 확인한다. | 수집 실패나 미확인이 남으면 실패하여 최종 DagRun 결과에 남긴다. |

관찰은 Task 재시도 중이거나 상태·계획·분기 기록이 누락됐을 때 성공을 추정하지 않는다.
정상 0건은 정상 원문과 완료 결과로, 빈 mapped 작업이나 선택되지 않은 분기의 `skipped`는
실제 계획과 분기 기록으로 설명되어야 한다. 설명되지 않는 skip은 `UNCONFIRMED`로 남기며
Backend 실패도 임의로 확정하지 않는다.

Backend 통신의 일시 오류는 통지 Task에서 재시도한다. 통지가 성공해도 이미 실패한 수집 Task와
최종 결과 확인 Task를 성공으로 바꾸지 않는다. 통지 복구가 끝난 뒤에도 실제 수집 실패는 최종 DagRun 실패로 남는다.
면허제한이 실패했다는 이유로 독립된 참가가능지역·구매품목 수집까지 실패시키지 않으며,
이미 저장한 원문과 완료 결과도 보존한다. 선행 공고 목록 실패로 후속 operation을 닫는 경우와는 구분한다.

Airflow DagRun 상태와 Backend Run 상태는 별도 장부다. DagRun 실패만으로 Backend Run의 종료를 추정하지 않는다.
통신 복구 후에는 [같은 회차의 실패 통지만 복구하는 절차](recovery-and-readiness.md#같은-회차의-실패-통지만-복구하기)에 따라
해당 통지 Task만 다시 실행한다. 실패 통지를 보내기 위해 원문 수집 전체를 다시 실행하지 않는다.

## 전체 순서

```mermaid
sequenceDiagram
    participant T as 예약·수동·백필 Trigger
    participant A as Airflow DAG
    participant N as 나라장터 API
    participant B as Mate Backend

    T->>A: DagRun 시작 또는 수동 요청 claim
    A->>B: Collection Run 생성·조회
    B-->>A: collectionRunId와 operation 목록
    A->>N: window/target 첫 페이지 조회
    N-->>A: 원본 JSON
    A->>B: Source Payload ingest
    B-->>A: 접수 상태
    Note over B: commit 이후 비동기 처리
    A->>N: 나머지 page/target 조회
    A->>B: 각 Source Payload ingest
    loop 처리 중인 Job이 있는 동안
        A->>B: operation readiness 조회
        B-->>A: pending/failed/counts/readyToComplete
    end
    alt 완료 조건 충족
        A->>B: operation complete
        B-->>A: operationStatus와 runStatus
    else 명시적 실패 finalizer 실행
        A->>B: operation failure
        B-->>A: 실패 종료 결과 또는 기존 terminal 결과
    end
    Note over A: 통합 공고 수집은 최종 결과 확인 Task로 실제 수집 실패를 보존
```

## 책임 표

| 책임 | `mate-pipelines` / Airflow | `mate-backend` |
| --- | --- | --- |
| 예약, 백필, Task 의존관계 | 소유 | 수동 업무 요청의 제출·claim API 제공 |
| Window와 page plan | 소유 | 입력과 연결 범위 검증 |
| 나라장터 호출과 외부 재시도 | 소유 | 관리자 수동 요청의 업무 상태 보존 |
| Collection Run | 생성·완료·실패 API 호출 | Run, operation, key와 상태 소유 |
| Source Payload | 원본과 요청 정보를 전달 | 멱등 접수와 원본 보존 |
| 비동기 정규화 | 상태만 확인 | 실행, 복구, 도메인 반영 소유 |
| Readiness | Sensor로 반복 조회 | Job·target 집계와 완료 가능 여부 계산 |
| Operation별 대상 범위 | 호출 plan과 snapshot API 순서 조율 | Run 공고, snapshot, 연결·제외 규칙 소유 |
| 최종 업무 데이터 | 직접 쓰지 않음 | DB schema, 현재 게시값과 실패 근거 소유 |

## Control plane 상태와 업무 데이터

### 날짜별 조회 범위는 실행 횟수가 아니다

날짜 화면의 30분 칸은 실제로 조회·처리된 시간 범위를 겹쳐 보여주는 표시 단위다.
하루 백필 한 번을 가상의 48개 실행으로 저장하지 않는다. 업무 종류와 등록/변경 기준별로
검증된 구간의 합집합을 계산하고, 각 칸에서 실제 Run과 페이지 근거를 확인한다.

관리 밖·미래·유예·근거 불명과 정상 0건을 구별한다. 과거 실행에 충분한 페이지 근거가 없다면
Run이 성공했다는 이유만으로 전 구간을 소급 인증하지 않는다.
새 재수집이 실패해도 이전의 검증 근거는 보존하고 최근 실패를 별도로 보여준다.

목록 조회가 검증됐어도 상세 값이 모두 공개됐다는 뜻은 아니다. 상세 단계가 실패하더라도 이미
확인된 목록 범위는 사라지지 않는다. 날짜 수준의 상세 확보를 산정할 근거가 없으면 `UNKNOWN`으로 남긴다.

두 종류의 데이터를 섞어 읽지 않는다.

**Control plane 상태**는 실행을 안전하게 운영하기 위한 장부다.

- Airflow DagRun과 Task 상태
- Collection Run과 operation 상태
- Processing Job 상태와 readiness count
- page·target 식별자, 재시도와 실패 코드

**업무 데이터**는 제품이 조회하고 추천에 사용하는 사실이다.

- 공고 기본 정보
- 현재 게시된 업종·면허와 참가가능지역
- 기초금액과 A값
- 구매품목, 개찰·낙찰 결과
- 원본 item 실패와 이전 정상 값 보존 근거

DagRun이 성공했다는 사실은 모든 공고의 모든 보강 값이 존재한다는 뜻이 아니다.
Operation이 `PARTIALLY_FAILED`여도 정상 item은 업무 데이터에 반영될 수 있다.
반대로 Source Payload가 접수됐어도 Job이 pending이면 아직 업무 데이터 반영이 끝나지 않았다.

`NO_ROWS` 같은 값도 “API 응답에 행이 없었다”는 수집 결과다.
모든 operation에서 곧바로 법적 제한 없음이나 업무상 해당 없음으로 일반화하지 않는다.

## 관련 문서

- [시스템 전체 구조](../../overview/system-overview.md)
- [Source payload 처리](source-payload-processing.md)
- [Source payload 복구와 readiness](recovery-and-readiness.md)
- [ADR-0001 Airflow를 주 수집 오케스트레이터로 사용](../../decisions/ADR-0001-use-airflow-for-collection.md)
- [ADR-0005 Window 기반 수집과 Collection Run 사용](../../decisions/ADR-0005-window-collection-run-pattern.md)
- [ADR-0006 Backend 소유 비동기 Source Payload 처리 Job 사용](../../decisions/ADR-0006-backend-owned-async-source-payload-processing.md)
- [개찰·낙찰 결과 수집](bid-results.md)

통합 공고 수집의 판정 기준은 [실제 Task 상태·계획·분기 판정](https://github.com/mate-pjt/mate-pipelines/blob/08d8a118880ec892c1d7889804087f6f14841fcf/components/mate_pipelines/bid_notice_enrichment/operation_finalization.py),
관찰·통지·최종 판정의 분리는 [종료 Task 구성](https://github.com/mate-pjt/mate-pipelines/blob/08d8a118880ec892c1d7889804087f6f14841fcf/components/mate_pipelines/bid_notice_enrichment/collection_run_flow.py)에서 확인한다.

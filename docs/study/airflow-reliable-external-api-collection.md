# Airflow로 외부 API 수집을 운영 가능한 흐름으로 만드는 법

> 5분마다 API를 호출하는 기능은 쉽게 만들 수 있다. 어려운 부분은 중복, 누락, 비동기 처리, 부분 실패와 서버 장애가 함께 발생해도 수집 실행을 정확히 끝내는 것이다. 이 글은 Mate의 나라장터 기초금액·A 수집 설계를 예로 들어 그 판단 과정을 설명한다.

## 1. 처음에는 무엇이 단순해 보였나

기초금액 수집 요구사항을 아주 짧게 쓰면 다음과 같다.

```text
5분마다 나라장터 API 호출
-> 받은 JSON을 Backend에 전달
```

하지만 실제 운영에서는 바로 질문이 늘어난다.

- 10:30 실행이 실패하면 10:20~10:30 데이터는 누가 다시 가져오는가?
- 10:30과 10:35 실행 구간이 겹치면 같은 데이터가 두 번 저장되지 않는가?
- Backend가 JSON을 받은 뒤 비동기로 처리한다면 Airflow는 언제 완료를 선언해야 하는가?
- 100개 중 1개만 실패하면 99개 성공도 버려야 하는가?
- Airflow가 실패했는데 Backend의 실행 상태가 계속 처리 중으로 남으면 어떻게 하는가?
- 수동 재수집과 정기 수집이 동시에 나라장터를 호출하면 누가 먼저 실행되는가?

이 질문에 답하지 않은 cron 작업은 “호출 코드”일 뿐, 운영 가능한 수집 파이프라인은 아니다.

## 2. 먼저 실행 단위를 구분한다

용어를 섞으면 상태와 건수를 이해하기 어렵다.

| 단위 | 의미 | 예시 |
|---|---|---|
| DAG Run | Airflow가 실행한 한 번의 작업 흐름 | 10:30 기초금액 WINDOW 실행 |
| Collection Run | Backend가 기록한 수집 실행 장부 | 10:20~10:30 BASE_AMOUNT 수집 |
| Operation | Run 안의 업무 종류 | `BASE_AMOUNT` |
| API 호출 | 나라장터에 보낸 한 번의 요청 | 1페이지 조회 |
| Source Payload | API 호출 한 번에서 받은 원문 JSON 묶음 | 공고 100건이 든 JSON 한 개 |
| Processing Job | 원문 JSON 묶음을 Backend가 처리하는 작업권 | source payload 42번 처리 |
| Item | 원문 배열 안의 개별 데이터 | 특정 공고의 기초금액 한 건 |

핵심은 **원문 JSON 한 건이 공고 한 건이라는 뜻이 아니라는 것**이다.

```text
나라장터 1페이지 호출
-> 원문 JSON 1개
-> Processing Job 1개
-> 내부 item 0~999개
```

따라서 Job 3개가 완료됐다는 말은 공고 3개를 처리했다는 뜻이 아니라, 원문 페이지 세 묶음을 처리했다는 뜻이다.

## 3. 왜 공고 수집과 기초금액 수집을 분리했나

공고 등록과 기초금액 공개는 같은 시각에 일어나지 않는다.

```text
09:00 공고 등록
14:20 기초금액 공개
다음 날 10:00 A값 공개
```

09:00 공고 수집 흐름에 기초금액을 붙이면 09:00에는 아직 없는 데이터를 보게 된다. 이후 별도 재확인이 없다면 영원히 비어 있을 수 있다.

그래서 Mate는 세 흐름으로 나눈다.

```mermaid
flowchart TD
    W["WINDOW 수집<br/>새로 공개된 기초금액"]
    R["자동 재확인<br/>아직 공개되지 않은 공고"]
    M["수동 재수집<br/>운영자가 지정한 공고"]
    W --> B["Backend 원문 접수"]
    R --> B
    M --> B
```

WINDOW는 새 공개분을 넓게 가져오고, 자동 재확인은 아직 미공개인 공고를 단건으로 다시 확인하며, 수동 재수집은 운영 복구를 담당한다. 서로 목적이 다르므로 하나의 거대한 DAG로 합치지 않는다.

## 4. 5분 주기인데 왜 최근 10분을 조회하나

5분마다 정확히 5분만 조회하면 경계에서 늦게 노출된 데이터가 빠질 수 있다.

```text
10:30 실행: 10:25~10:30 조회

기초금액 공개 시각: 10:29:58
나라장터 조회 화면에 실제 반영: 10:30:07
```

10:30 호출 때는 아직 보이지 않고, 10:35 실행은 10:30 이후만 조회한다면 이 데이터는 누락된다.

그래서 5분마다 최근 10분을 조회한다.

```text
10:30 실행 -> 10:20~10:30
10:35 실행 -> 10:25~10:35
```

5분이 겹치므로 늦게 노출된 데이터가 다음 실행에 다시 포함될 가능성이 생긴다.

### 중복은 괜찮은가

겹침을 사용하면 중복 호출은 의도적으로 발생한다. 중복을 막는 책임은 시간 구간을 억지로 자르는 것이 아니라 멱등성에 둔다.

```text
같은 논리 요청
-> 같은 requestKey
-> Backend가 기존 원문과 Job 반환
-> 중복 저장 없음
```

겹침은 누락 가능성을 낮추고, requestKey는 중복 반영을 막는다. 둘은 함께 있어야 한다.

## 5. overlap과 backfill은 서로 대체할 수 없다

5분 overlap은 몇 초 또는 몇 분 늦게 노출된 데이터에 강하다. 하지만 Airflow가 한 시간 동안 완전히 멈췄다면 해결하지 못한다.

```text
10:00~11:00 Airflow 중단
11:05 실행 -> 최근 10분만 조회
```

10시대 전체 데이터는 overlap 범위 밖이다. 이때 필요한 것이 BACKFILL이다.

| 장치 | 해결하는 문제 |
|---|---|
| overlap | 시간 경계와 짧은 반영 지연 |
| Task retry | 한 번의 HTTP timeout, 429, 5xx |
| BACKFILL | 과거 시간 구간 전체 누락 |

MVP에서는 `catchup=false`를 유지하고, 누락 구간을 명시적으로 BACKFILL한다. `catchup=true`는 편리하지만 오래 멈춘 뒤 많은 과거 Run이 한꺼번에 생성될 수 있다. 외부 API 부하, 시작 시각, 멱등성과 동시 실행 한도를 충분히 검증한 뒤 켜는 편이 안전하다.

Airflow 공식 문서도 backfill을 과거 날짜 범위의 Dag Run을 만드는 별도 기능으로 설명하고, 재처리 정책과 `max_active_runs`를 따로 제어할 수 있게 한다.

## 6. 왜 원문 수집과 Backend 전달을 한 Task에 묶나

다음처럼 Task를 나누면 첫 Task 반환값이 XCom에 저장된다.

```text
Task A: 나라장터 JSON 조회
-> XCom에 큰 원문 JSON
Task B: XCom JSON을 Backend 전달
```

XCom은 Task 사이의 작은 제어 정보를 전달하기 위한 기능이다. 업무 원문 저장소로 사용하면 Airflow metadata DB가 커지고 원문 보존 책임도 Backend와 중복된다.

Mate는 한 Task 안에서 처리한다.

```text
나라장터 page 조회
-> 같은 Task 메모리에서 Backend 전달
-> 원문 지역 변수 폐기
-> pageNo와 totalCount만 XCom 반환
```

첫 페이지는 다음 페이지 수를 계산해야 하므로 작은 pagination 정보만 반환한다. 나머지 페이지 Task는 다음 Task가 사용할 값이 없으므로 XCom 자체를 만들지 않는다.

```python
def collect_first_page(...):
    payload = nara_client.get_page(...)
    backend_client.post_source_payload(payload)
    return {"pageNo": 1, "totalCount": read_total_count(payload)}

def collect_remaining_page(...):
    payload = nara_client.get_page(...)
    backend_client.post_source_payload(payload)
    # 반환값 없음
```

## 7. Backend에 먼저 원문을 저장하는 이유

나라장터 응답에 잘못된 `totalCount`가 들어왔다고 해보자.

```text
payload는 JSON 객체
items도 존재
totalCount="UNKNOWN"
```

Airflow가 `totalCount`부터 검증하고 실패하면 장애 당시 원문은 어디에도 남지 않는다. 나중에 왜 실패했는지 재현하기 어렵다.

그래서 요청 envelope를 만들 수 있다면 먼저 Backend에 보존한다.

```text
나라장터 응답 수신
-> Backend 원문 저장
-> totalCount 검증
-> 잘못됐으면 Task 실패
```

원문 테이블은 정상 데이터 저장소이면서 장애의 증거다. 단, `payload` 자체가 객체가 아니어서 Backend DTO조차 만들 수 없다면 로컬 계약 오류로 즉시 실패한다.

## 8. HTTP 성공과 데이터 처리 완료는 다르다

Airflow가 Backend에 원문을 POST해 200을 받았다고 해서 정규화가 끝난 것은 아니다.

```text
Airflow POST
-> Backend가 원문 + Job 저장
-> HTTP 200 RECEIVED
-> commit 후 비동기 Worker 실행
-> 파싱과 DB 반영
-> Job PROCESSED
```

HTTP 200은 “원문을 안전하게 접수했다”는 뜻이다. 그래서 Airflow는 readiness API를 확인한 뒤 complete를 호출한다.

```mermaid
sequenceDiagram
    participant A as Airflow
    participant B as Backend API
    participant W as Backend Worker

    A->>B: 원문 JSON POST
    B-->>A: RECEIVED
    B->>W: commit 이후 Job 제출
    W->>W: 파싱·정규화·저장
    A->>B: readiness 조회
    B-->>A: pending=1, ready=false
    A->>B: 60초 뒤 readiness 조회
    B-->>A: pending=0, ready=true
    A->>B: operation complete
```

## 9. 왜 Sensor는 reschedule 모드인가

Backend 처리는 대부분 빠르지만 장애와 재시도 때문에 수분 걸릴 수 있다. 일반 반복문으로 60초마다 조회하면 기다리는 동안 Airflow worker 하나를 계속 차지한다.

`reschedule` Sensor는 한 번 확인하고 조건이 아직 충족되지 않으면 worker를 반납한다.

```text
10:30:00 readiness 확인 -> 아직 처리 중
10:30:01 worker 반납
10:31:00 다시 worker를 받아 확인
```

Mate 설정은 다음과 같다.

```text
mode=reschedule
poke interval=60초
timeout=30분
```

Airflow 공식 문서에 따르면 `reschedule` Sensor의 `timeout`은 전체 대기 한도다. 이를 넘으면 `AirflowSensorTimeout`으로 즉시 실패한다. 반면 각 조회 중 네트워크 오류 같은 일반 실패에는 Task retry가 적용될 수 있다.

현재 규모에서는 custom deferrable operator보다 `reschedule`이 단순하고 충분하다. 대기 Sensor 수가 크게 늘어 reschedule 자체의 반복 스케줄링 비용이 문제가 될 때 deferrable operator를 검토한다.

## 10. 재시도는 왜 한 종류가 아닌가

Mate에는 세 시간 규모의 재시도가 있다.

### 10.1 Airflow HTTP 재시도

```text
timeout, 429, 5xx
-> 최초 실행
-> 1분 뒤 재시도
-> 2분 뒤 마지막 재시도
```

```python
retries = 2
retry_delay = timedelta(minutes=1)
retry_exponential_backoff = True
max_retry_delay = timedelta(minutes=2)
```

`retries=2`는 총 두 번 실행한다는 뜻이 아니라, 최초 실행 뒤 두 번 더 시도한다는 뜻이다. 최대 실행 횟수는 세 번이다.

인증 오류나 잘못된 요청값은 기다려도 해결되지 않는다. 이런 오류는 `AirflowFailException`으로 즉시 실패시켜 남은 재시도를 소비하지 않는다.

### 10.2 Backend Processing Job 재시도

원문 접수는 성공했지만 Backend의 DB 연결이나 내부 처리에서 일시 장애가 발생할 수 있다. 이 재시도는 Airflow의 나라장터 호출 재시도와 다른 구간이다.

```text
Airflow: 원문 전달까지 책임
Backend Job: 저장된 원문의 정규화까지 책임
```

### 10.3 대상 재확인 backoff

기초금액이 아직 공개되지 않은 것은 장애가 아니다. 몇 분 뒤 다시 확인할 업무 상태다. 기술 장애가 반복된 대상도 매 5분 무한 호출하지 않고 간격을 늘린다.

```text
10분 -> 30분 -> 2시간 -> 운영 검토
```

이 세 재시도는 같은 일을 세 번 하는 것이 아니다.

| 계층 | 질문 |
|---|---|
| Airflow retry | 방금 HTTP 호출이 일시적으로 실패했는가? |
| Backend Job retry | 저장된 원문 처리가 일시적으로 실패했는가? |
| target backoff | 이 공고를 업무적으로 언제 다시 확인할 것인가? |

## 11. 부분 실패를 어떻게 보존하나

자동 재확인 대상이 A, B, C 세 건이라고 해보자.

```text
A: 기초금액 수집 성공
B: 나라장터 timeout 최종 실패
C: A값 수집 성공
```

B 때문에 A와 C를 버리면 성공 데이터를 잃고 다음 실행에서 불필요한 호출도 늘어난다. 따라서 B의 기술 실패를 별도로 Backend에 보고하고 A와 C는 정상 처리한다.

```text
성공 2 + 실패 1
-> 성공 원문과 정규화 결과 보존
-> B의 실패와 nextCheckAt 기록
-> operation PARTIALLY_FAILED
```

하지만 한 페이지 전체가 실패한 WINDOW 수집은 다르다. 그 페이지 안에 어떤 item이 있었는지조차 알 수 없으므로 operation을 `FAILED`로 끝낸다.

| 실패 단위 | 최종 판단 |
|---|---|
| 원문 내부 item 일부 실패 | 정상 item 보존, `PARTIALLY_FAILED` 가능 |
| 단건 재확인 대상 일부 외부 호출 실패 | 다른 대상 보존, `PARTIALLY_FAILED` |
| WINDOW page 전체 실패 | 데이터 누락 가능, `FAILED` |
| 모든 재확인 대상 외부 호출 실패 | 성공 원문 없음, `FAILED` |

## 12. DAG 실패만 기록하면 왜 부족한가

Airflow에서 Task가 실패했는데 Backend operation이 계속 `PENDING`이면 두 시스템의 장부가 어긋난다.

```text
Airflow: FAILED
Backend: PENDING
```

운영자는 Backend만 보고 아직 처리 중이라고 오해할 수 있다. 따라서 Collection Run을 만든 뒤 파이프라인이 최종 실패하면 Backend failure API를 호출해 operation도 닫는다.

```text
Collection Run 생성 전 실패
-> Backend에 닫을 실행 없음
-> DAG만 실패

Collection Run 생성 후 실패
-> operation failure 호출
-> Backend FAILED
-> DAG FAILED
```

complete와 failure는 terminal 멱등이어야 한다. complete가 실제 반영됐지만 HTTP 응답만 유실된 뒤 failure가 호출되어도 기존 `COMPLETED`를 `FAILED`로 뒤집지 않아야 한다.

## 13. Pool은 왜 DAG별 제한이 아니어야 하나

나라장터를 호출하는 DAG가 세 개 이상이면 각 DAG의 동시 실행 수만 제한해도 전체 요청량은 커질 수 있다.

```text
공고 DAG 4개
기초금액 DAG 4개
면허제한 DAG 4개
-> 전체 12개 동시 호출
```

`nara_api` 공용 Pool을 4칸으로 두면 어떤 DAG에서 시작했든 나라장터 HTTP Task는 전체 네 개까지만 실행된다. Pool이 찼다면 나머지는 worker에서 대기하지 않고 Airflow queue에 남는다.

우선순위도 함께 사용한다.

```text
수동 복구: 100
일반 WINDOW: 50
자동 재확인: 10
```

운영자가 긴급하게 누른 수동 복구가 낮은 우선순위의 자동 재확인 100건 뒤에서 오래 기다리지 않게 하기 위함이다. Airflow 공식 문서도 Pool의 빈 slot이 생길 때 priority weight에 따라 queued task를 선택한다고 설명한다.

## 14. 최종 운영 흐름

```mermaid
flowchart TD
    S["5분 schedule"] --> T["최근 10분 window 계산"]
    T --> C["Collection Run 생성"]
    C --> N["나라장터 page 조회"]
    N --> P["Backend 원문 선보존"]
    P --> J["Backend 비동기 Job"]
    J --> R{"readiness"}
    R -->|"pending"| Q["worker 반납 후 60초 대기"]
    Q --> R
    R -->|"ready"| D["complete"]
    R -->|"failed / timeout / 모순"| F["failure"]
```

이 구조에서 각 시스템의 책임은 분명하다.

| 시스템 | 책임 |
|---|---|
| Airflow | 시간 구간, pagination, 외부 호출, 재시도, 흐름 종료 |
| Backend API | 원문과 실행 장부의 멱등 접수 |
| Backend Worker | 파싱, 정규화, DB 반영, 내부 재시도 |
| PostgreSQL | 실행 상태, 처리권, token, 도메인 결과의 최종 일관성 |

## 15. 디버깅할 때 보는 순서

문제가 생기면 한꺼번에 모든 로그를 보지 않고 실행 단위 순서로 확인한다.

1. Airflow DagRun이 생성됐는가?
2. Collection Run ID가 발급됐는가?
3. 나라장터 page Task가 몇 페이지까지 성공했는가?
4. Backend source payload와 Processing Job이 저장됐는가?
5. Job은 `RECEIVED`, `PROCESSING`, `RETRY_WAIT`, terminal 중 어디인가?
6. readiness의 pending, failed, ready 값은 무엇인가?
7. complete 또는 failure가 호출됐는가?
8. Backend operation과 전체 Collection Run의 최종 상태는 무엇인가?

이 순서를 따르면 “Airflow 호출 실패”, “원문 접수 후 Worker 실패”, “정규화 완료 후 operation 종료 실패”를 구분할 수 있다.

## 16. 면접에서 1분으로 설명한다면

> 외부 API 수집을 단순 cron 호출로 끝내지 않고 Airflow와 Backend의 실행 장부를 연결했습니다. 5분마다 최근 10분을 조회해 경계 누락을 줄이고, requestKey 멱등성으로 겹친 데이터의 중복 반영을 막았습니다. 원문은 Backend에 먼저 보존하고 비동기 Job으로 정규화하며, Airflow는 reschedule Sensor로 worker를 점유하지 않고 readiness를 확인합니다. HTTP 재시도, Backend Job 재시도, 업무 대상 재확인 backoff를 서로 다른 계층으로 분리했고, page 전체 실패와 item 부분 실패를 구분해 operation을 COMPLETED, PARTIALLY_FAILED, FAILED로 확정합니다. 모든 나라장터 Task는 공용 Pool을 사용해 여러 DAG의 전체 동시 호출 수도 제한했습니다.

## 17. 결론

운영 가능한 외부 API 수집의 핵심은 호출 코드 자체가 아니다.

```text
어떤 시간을 읽는가
-> 중복과 누락을 어떻게 다루는가
-> 원문을 어디에 보존하는가
-> 비동기 완료를 누가 확인하는가
-> 실패한 실행을 어떻게 닫는가
-> 여러 DAG의 전체 부하를 어떻게 제한하는가
```

Mate의 선택은 가장 복잡하거나 이론적으로 가장 높은 성능을 내는 구조가 아니다. 작은 Airflow 운영 환경에서도 이해하고 복구할 수 있으면서, 데이터 누락과 상태 불일치를 구조적으로 줄이는 균형점이다.

## 참고 자료

- [Apache Airflow Tasks: timeout, Sensor timeout, AirflowFailException](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html)
- [Apache Airflow Deferrable Operators and reschedule Sensor](https://airflow.apache.org/docs/apache-airflow/stable/authoring-and-scheduling/deferring.html)
- [Apache Airflow Backfill](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/backfill.html)
- [Apache Airflow Pools](https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/pools.html)
- [Apache Airflow Priority Weights](https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/priority-weight.html)
- `mate-pipelines/docs/reference/nara/조달청_OpenAPI참고자료_나라장터_입찰공고정보서비스_1.2.docx`
- `mate-pipelines/implementation_plan.md` (`MAT-42`)

# Airflow 데이터 파이프라인

> 이 문서는 Mate에서 나라장터 데이터를 어떻게 수집하고, backend로 넘기고, 추천 가능한 데이터로 적재하는지 설명한다. Airflow 자체 학습은 `docs/study`에 두고, 여기서는 우리 서비스의 실제 운영 흐름을 다룬다.

## Agent Quick Route

- 전체 데이터 흐름만 확인할 때: `전체 큰 그림`만 읽는다.
- Airflow와 Spring backend 책임을 구분할 때: `기본 역할`, `Airflow와 backend의 경계`만 읽는다.
- Source Payload ingest/process 흐름을 확인할 때: `Source Payload 요청 흐름`, `Source Payload 정규화 요청 흐름`, `Source Payload 상태 전이`만 읽는다.
- window 기반 보강 수집을 확인할 때: `Collection Run과 Operation Complete`만 읽는다.
- 면허/업종/참가가능지역 보강 API 작업을 할 때: `보강 API 수집 메모`와 해당 `collect_*` 섹션만 읽는다.
- Airflow 학습 설명이 필요할 때: 이 문서가 아니라 `docs/study`를 확인한다.

## 기본 역할

Airflow는 나라장터 데이터 수집 작업을 일정에 따라 실행하고, 각 단계의 성공/실패/재시도 상태를 관리한다.

Spring backend가 모든 수집 스케줄을 직접 갖는 대신, 장기적으로는 Airflow를 주 수집 경로로 둔다.

## 왜 Spring Scheduler만으로 하지 않는가

Spring Scheduler로도 단순한 정기 호출은 가능하다.

하지만 Mate의 수집 흐름은 점점 다음처럼 커진다.

- 공고 목록 수집
- 공고 상세 보강
- 면허/업종 제한 수집
- 참가가능지역 수집
- 첨부파일 다운로드
- 첨부파일 텍스트 추출
- AI 자격조건 파싱
- 실패 재시도
- 과거 기간 백필
- 운영자 수동 재처리

이 흐름을 모두 Spring Scheduler 안에 넣으면 API 서버가 "사용자 요청 처리"와 "긴 배치 작업 운영"을 동시에 책임지게 된다.

Airflow를 쓰면 수집 작업을 별도 운영 단위로 분리할 수 있다.

| 구분 | Spring Scheduler 중심 | Airflow 중심 |
|---|---|---|
| 장점 | 단순하고 배포가 하나 | 작업 흐름, 재시도, 백필, 모니터링에 강함 |
| 단점 | 긴 작업과 API 서버 책임이 섞임 | Airflow 운영 비용과 학습 필요 |
| Mate 판단 | 초기 실험은 가능 | 장기 주 수집 경로로 적합 |

## 전체 큰 그림

```mermaid
flowchart LR
    N["나라장터 API"] --> A["mate-pipelines<br/>Airflow DAG"]
    A --> C["mate-backend<br/>Collection Run API"]
    A --> B["mate-backend<br/>Source Payload Ingest API"]
    B --> R["bid_notice_source_payloads<br/>원본 JSON"]
    A --> P["mate-backend<br/>Source Payload Process API"]
    R --> P
    P --> D["정규화 서비스<br/>jOOQ 기반 저장"]
    D --> M["도메인 테이블<br/>bid_notices, industries, regions"]
    D --> Q["추천/검색 색인"]
    A --> O["mate-backend<br/>Operation Complete API"]
    O --> S["공고별 보강 상태<br/>HAS_ROWS, NO_ROWS, FAILED"]
    Q --> U["사용자 추천 API"]
```

핵심은 Airflow가 나라장터에서 데이터를 가져오고, backend가 그 데이터를 Mate 도메인으로 해석한다는 점이다.

원본 저장과 정규화 실행은 분리한다. Airflow는 원본 저장 API 응답으로 `sourcePayloadId`를 받은 뒤, 다음 task에서 backend 정규화 API를 명시적으로 호출한다. 이렇게 해야 Airflow UI에서 "수집은 됐지만 정규화가 실패한 상태"와 "정규화까지 끝난 상태"를 구분할 수 있다.

window 기반 보강 수집에서는 여기에 `collection run`과 `operation complete`가 추가된다. Airflow가 이번 실행의 시간 범위를 하나의 run으로 만들고, 각 원천 API 작업이 끝날 때 backend에 완료를 알려준다. 그래야 backend가 "API 응답에 row가 없던 공고"도 `NO_ROWS` 같은 상태로 확정할 수 있다.

## 1차 DAG 흐름

```mermaid
flowchart TD
    A["daily_nara_bid_sync<br/>나라장터 공고 정기 수집 DAG"] --> B["collect_bid_notice_list<br/>공고 목록 페이지 수집"]
    B --> C["send_source_payload<br/>backend ingest API 호출"]
    C --> D["store_source_payload<br/>원본 JSON 저장"]
    D --> E["normalize_bid_notices<br/>backend process API 호출"]
    E --> N["정규화 서비스<br/>공고 기본 정보 정규화"]
    N --> F["upsert_search_indexes<br/>업종/지역/금액/마감일 색인"]
```

`daily_nara_bid_sync`는 하나의 Airflow DAG다.

DAG는 "나라장터 공고 데이터를 주기적으로 수집하고, 추천에 필요한 형태로 가공하는 작업 묶음"이다.

각 task는 다음 의미를 가진다.

| Task | 쉬운 설명 | 주 책임 |
|---|---|---|
| `collect_bid_notice_list` | 나라장터에서 새 공고 목록을 가져온다 | Airflow |
| `send_source_payload` | 가져온 원본 응답을 backend에 전달한다 | Airflow |
| `store_source_payload` | 원본 JSON을 중복 없이 저장한다 | Backend |
| `normalize_bid_notices` | Airflow가 backend 정규화 API를 호출하고, backend가 `bid_notices`에 저장한다 | Airflow + Backend |
| `upsert_search_indexes` | 업종/지역/금액/마감일 등 추천 필터용 데이터를 갱신한다 | Backend |

Airflow task 이름은 기술적인 이름이지만, 실제 의미는 "외부 데이터를 가져오고, backend가 처리할 단계를 명시적으로 진행시키는 것"이다.

## 보강 API 수집 메모

면허제한, 참가가능지역, 기초금액은 공고별 단건 호출만 전제로 설계하지 않는다.

나라장터 입찰공고정보서비스 문서상 이들 operation은 `bidNtceNo` 기반 단건 조회뿐 아니라 `inqryBgnDt`, `inqryEndDt`, `pageNo`, `numOfRows` 기반 기간 조회 흐름도 가진다. 따라서 대량 수집은 공고번호를 하나씩 넣는 방식이 아니라 기간 window 단위 pagination으로 검토한다.

향후 이 영역을 설계할 때의 기본 방향은 다음과 같다.

```text
Airflow
-> 기간 window 기준으로 면허제한/참가가능지역/기초금액 원본 API 호출
-> 응답 원문 JSON을 backend source payload API로 전달

Backend
-> 원본 payload 저장
-> bidNtceNo + bidNtceOrd 기준으로 bid_notices와 매핑
-> 면허/지역/금액 도메인 테이블로 정규화
-> 일부 item 매핑 실패는 별도 실패 기록 또는 부분 성공 상태로 관리
```

이 메모의 기본 방향은 MAT-26/MAT-27에서 `collection run + operation complete` 구조로 확정했다. 면허제한을 먼저 적용하고, 참가가능지역과 기초금액도 같은 운영 모델로 확장한다.

## Collection Run과 Operation Complete

`collection run`은 Airflow가 담당한 한 번의 수집 묶음이다.

예를 들어 Airflow가 2026-07-07 10:00부터 10:29까지의 공고를 수집한다면, 이 시간 범위 전체가 하나의 collection run이다.

```text
collection run
-> window: 2026-07-07 10:00 ~ 10:29
-> operation 1: 공고 목록 수집
-> operation 2: 면허제한 수집
-> later: 참가가능지역, 기초금액, 첨부파일
```

`operation complete`는 그 run 안에서 특정 원천 API 작업이 끝났다는 선언이다.

이 선언이 필요한 이유는 "응답에 row가 없었다"는 사실도 운영 상태로 남겨야 하기 때문이다.

예를 들어 이번 run에서 공고 A, B, C가 들어왔다고 하자.

```text
공고 목록 수집 결과:
- A
- B
- C

면허제한 API 응답:
- A의 면허제한 row
- C의 면허제한 row
```

이때 B는 실패일까? 아직 수집 전일까? 아니면 면허제한이 없는 공고일까?

Airflow가 `LICENSE_LIMIT` operation complete를 호출하면 backend는 이렇게 판단할 수 있다.

```text
A: 면허제한 row 있음 -> HAS_ROWS
B: 이번 run 대상인데 면허제한 row 없음 -> NO_ROWS
C: 면허제한 row 있음 -> HAS_ROWS
```

즉 source payload 저장은 "원본 페이지를 받았다"는 뜻이고, operation complete는 "이 operation의 모든 페이지 수집이 끝났다"는 뜻이다. 두 API는 역할이 다르다.

주수집 흐름은 다음처럼 본다.

```mermaid
sequenceDiagram
    participant A as Airflow
    participant N as 나라장터
    participant B as mate-backend

    A->>B: collection run 생성
    A->>N: 공고 목록 API window 조회
    A->>B: 공고 목록 source payload 저장
    B->>B: 공고 기본 정보 정규화
    A->>B: BID_NOTICE_LIST operation complete

    A->>N: 면허제한 API 같은 window 조회
    A->>B: 면허제한 source payload 저장
    B->>B: 면허제한 정규화 + 공고-업종 색인
    A->>B: LICENSE_LIMIT operation complete
    B->>B: row 없는 공고를 NO_ROWS로 확정
```

이 패턴은 이후 참가가능지역, 기초금액에도 그대로 적용한다.

## 향후 확장 DAG 흐름

```mermaid
flowchart TD
    A["새 공고 발견"] --> B["collect_base_amounts<br/>기초금액/예정가격 정보 수집"]
    A --> C["collect_license_limits<br/>업종/면허 제한 수집"]
    A --> D["collect_participation_regions<br/>참가가능지역 수집"]
    A --> E["download_attachments<br/>공고문/시방서/내역서 다운로드"]
    E --> F["extract_attachment_text<br/>PDF/HWP/DOCX 텍스트 추출"]
    F --> G["parse_qualification_with_ai<br/>AI 자격조건 파싱"]
    G --> H["validate_ai_result<br/>JSON 스키마/신뢰도 검증"]
    H --> I["save_recommendation_index<br/>추천 색인 갱신"]
```

향후 task별 의미는 다음과 같다.

### `collect_base_amounts`

기초금액, 예정가격 관련 정보를 수집한다.

이 데이터는 당장 공고 추천에는 필수는 아니지만, 나중에 금액 필터, 입찰 분석, 낙찰가 분석의 기반이 된다.

저장 후보:

- `bid_notices`
- `bid_notice_amounts`
- 원본 payload

### `collect_license_limits`

공고별 업종/면허 제한 정보를 수집한다.

예:

- 전기공사업 면허 필요
- 정보통신공사업 면허 필요
- 소방시설공사업 면허 필요

이 task의 결과는 1차 추천에서 매우 중요하다.

저장 후보:

- `industries`
- `bid_notice_industries`
- `bid_notice_qualification_requirements`

### `collect_participation_regions`

공고별 참가가능지역을 수집한다.

예:

- 서울 업체만 가능
- 서울/경기 업체 가능
- 전국 가능

이 값은 Mate의 1차 지역 필터 기준이다.

저장 후보:

- `regions`
- `bid_notice_participation_regions`
- 자격조건 요약 테이블

### `download_attachments`

공고문, 시방서, 내역서 같은 첨부파일을 내려받는다.

나라장터 구조화 API에 없는 조건이 첨부파일에 들어 있을 수 있다.

단, 첨부파일은 용량과 비용이 커질 수 있으므로 1차에서는 전체 다운로드를 후순위로 둔다.

저장 후보:

- `bid_notice_attachments`
- 외부 object storage, 예: S3
- 파일 메타데이터만 DB 저장

### `extract_attachment_text`

PDF, HWP, DOCX 파일에서 텍스트를 추출한다.

AI가 읽으려면 파일 자체보다 텍스트가 필요하다.

저장 후보:

- `bid_notice_attachment_texts`
- object storage의 text artifact

### `parse_qualification_with_ai`

추출한 텍스트를 AI에게 보내 자격조건을 구조화한다.

예:

- 실적 제한 있음
- 현장설명 필수
- 공동수급 가능
- 특정 인증 필요

AI 결과는 바로 확정값으로 쓰기보다 `confidence`, `raw evidence`, `review status`를 함께 저장하는 것이 안전하다.

### `validate_ai_result`

AI 결과가 우리가 정한 JSON schema에 맞는지 검사한다.

검증 예:

- 필수 필드가 있는가
- enum 값이 맞는가
- 원문 근거가 있는가
- 신뢰도가 너무 낮지 않은가

이상한 결과는 관리자 검토 대상으로 보낸다.

### `save_recommendation_index`

추천 API가 빠르게 조회할 수 있도록 검색/추천용 데이터를 갱신한다.

예:

```text
이 공고는 전기공사업 + 서울 + 2억대 + 마감 3일 남음
```

## Airflow와 backend의 경계

Airflow와 backend의 책임을 섞지 않는 것이 중요하다.

| 책임 | Airflow | Backend |
|---|---|---|
| 스케줄 실행 | 담당 | 담당하지 않음 |
| 외부 API 호출 | 담당 | 필요 시 보조 |
| 재시도/백필 | 담당 | 요청 단위 멱등성 제공 |
| 원본 저장 | 요청 전달 | 실제 저장 |
| 정규화 실행 트리거 | 담당 | process API 제공 |
| 도메인 정규화 | 직접 하지 않음 | 담당 |
| 추천 규칙 | 하지 않음 | 담당 |
| 사용자 API | 하지 않음 | 담당 |
| DB schema 소유 | 소유하지 않음 | 소유 |

Airflow가 DB에 직접 쓰는 방식을 완전히 금지하는 것은 아니다.

하지만 1차에서는 backend ingest API를 거치는 방향을 기본으로 한다.

이유:

- DB 스키마 소유권이 backend에 남는다.
- 정규화 규칙이 backend 한 곳에 모인다.
- Airflow 코드는 수집 흐름에 집중할 수 있다.
- 나중에 API 기반 재처리, 수동 재처리, 테스트가 쉬워진다.

## Source Payload 요청 흐름

Airflow가 나라장터 API 응답을 받으면 backend ingest API로 전달한다.

요청에는 보통 다음 정보가 필요하다.

| 필드 | 의미 |
|---|---|
| `source` | 외부 데이터 출처. 예: `NARA` |
| `operation` | 어떤 나라장터 operation 응답인지 |
| `collectionMode` | 정기 수집, 백필, 수동 재처리 등 수집 경로 |
| `requestKey` | 같은 요청을 중복 저장하지 않기 위한 키 |
| `requestParams` | API 호출 파라미터 |
| `payloadJson` | 원본 응답 JSON |
| `fetchedAt` | 수집 시각 |
| `itemCount` | 응답 item 수 |

`requestKey`는 멱등성을 위해 중요하다.

예를 들어 Airflow가 네트워크 오류 때문에 같은 페이지를 다시 보낼 수 있다. 이때 backend가 같은 payload를 중복 저장하면 추천 데이터가 흔들릴 수 있다.

`collectionMode`는 운영 추적을 위해 중요하다.

예:

- `SCHEDULED`: 매일 정기 수집
- `BACKFILL`: 과거 기간 재수집
- `MANUAL`: 운영자 수동 재처리
- `RETRY`: 실패 후 재시도

## Source Payload 정규화 요청 흐름

원본 저장 API는 원본 JSON을 안전하게 보존하고 `sourcePayloadId`를 반환한다.

그 다음 Airflow가 별도 task에서 backend process API를 호출한다.

예상 endpoint:

```http
POST /internal/v1/nara/source-payloads/{sourcePayloadId}/process
```

예상 응답:

```json
{
  "sourcePayloadId": 123,
  "processed": true,
  "status": "PARTIALLY_PROCESSED",
  "succeededItemCount": 99,
  "failedItemCount": 1
}
```

이 API는 사용자용 API가 아니라 Airflow와 운영자가 사용하는 내부 처리 API다.

Spring backend는 이 API 안에서 기존 source payload 처리 정책을 수행한다.

- processing token으로 payload를 선점한다.
- payload JSON을 operation별 parser로 해석한다.
- 정상 item은 도메인 테이블에 upsert한다.
- 오류 item은 failure table에 기록한다.
- 처리 결과에 따라 payload 상태를 변경한다.

정규화 API는 처음에는 동기 처리로 둔다. page 단위 payload를 처리하고 결과를 바로 반환하면 Airflow가 다음 task 진행 여부를 판단하기 쉽다. 처리량이 커지면 나중에 작업 등록 API와 상태 조회 API로 확장할 수 있다.

## Source Payload 상태 전이

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: 원본 저장 완료
    RECEIVED --> PROCESSING: Airflow가 process API 호출
    PROCESSING --> PROCESSED: 모든 item 정규화 성공
    PROCESSING --> PARTIALLY_PROCESSED: 일부 item 실패, 정상 item 저장
    PROCESSING --> RETRY_WAIT: 재시도 가능한 시스템 오류
    PROCESSING --> FAILED: 재시도 한도 초과 또는 치명 오류
    RETRY_WAIT --> PROCESSING: 재처리 요청
    PARTIALLY_PROCESSED --> PROCESSED: 실패 item 재처리 성공
    FAILED --> RECEIVED: 재처리 요청
```

상태 의미:

| 상태 | 의미 |
|---|---|
| `RECEIVED` | 원본은 저장됐지만 아직 정규화되지 않음 |
| `PROCESSING` | 정규화 작업이 payload를 선점하고 처리 중 |
| `RETRY_WAIT` | 일시적 시스템 오류로 다음 재시도를 기다림 |
| `PROCESSED` | payload 안의 모든 item이 정상 반영됨 |
| `PARTIALLY_PROCESSED` | 일부 item은 실패했지만 정상 item은 반영됨 |
| `FAILED` | 시스템 오류로 payload 전체 처리가 실패함 |

## 부분 실패 처리

나라장터 목록 API 한 페이지에 공고 100건이 들어있다고 가정한다.

그중 99건은 정상이고, 1건만 `bidNtceNo`가 없다면 전체를 실패시킬 필요는 없다.

Mate 정책:

- 필수키 누락, 형식 오류: 해당 item만 실패 기록
- 정상 item: 저장
- 일부 실패: payload 상태 `PARTIALLY_PROCESSED`
- DB 연결 실패, SQL 오류, 코드 버그: 전체 rollback 후 `FAILED`

이렇게 하면 데이터 수집률을 유지하면서도 어떤 공고가 빠졌는지 추적할 수 있다.

## 사용자 상세 조회 흐름

사용자가 공고 상세를 조회할 때 Airflow가 즉시 실행되는 것은 아니다.

기본 흐름은 다음과 같다.

```mermaid
sequenceDiagram
    participant U as 사용자
    participant B as mate-backend
    participant DB as 정규화 DB

    U->>B: 공고 상세 조회
    B->>DB: 저장된 공고/업종/지역/자격조건 조회
    DB-->>B: 이미 정리된 데이터 반환
    B-->>U: 상세 응답
```

즉 Airflow는 뒤에서 미리 데이터를 준비해두고, 사용자는 backend가 저장해둔 결과를 빠르게 조회한다.

향후 첨부파일 AI 파싱도 같은 구조다.

```text
Airflow가 새 공고 발견
-> 첨부파일 텍스트 추출
-> AI 파싱
-> 결과 저장

사용자 상세 조회
-> DB에 저장된 파싱 결과 즉시 표시
```

## 운영 시나리오

### 정기 수집

매일 정해진 시간에 최근 공고를 수집한다.

목표:

- 새 공고 반영
- 변경 공고 반영
- 마감일 변경 등 업데이트 반영

### 백필

과거 기간을 다시 수집한다.

필요한 상황:

- 초기 데이터 구축
- 장애로 누락된 기간 복구
- 새 필드를 추가한 뒤 과거 데이터를 재처리

### 수동 재처리

운영자가 특정 payload 또는 특정 공고를 다시 처리한다.

필요한 상황:

- 일부 item 실패
- 매핑 오류 수정 후 재처리
- AI 파싱 결과 개선 후 재처리

### 장애 복구

Airflow task가 실패하면 재시도한다.

Backend ingest API는 같은 요청이 여러 번 와도 안전해야 한다.

그래서 `requestKey`와 source payload 상태 관리가 필요하다.

## 1차 구현 범위

1차에서 한다.

- 나라장터 공고 목록 수집 DAG
- backend ingest API 호출
- backend process API 호출
- source payload 원본 저장
- 공고 기본 정보 정규화
- source payload 상태 관리
- 부분 실패 기록
- requestKey 기반 중복 방지
- collectionMode 저장

1차에서 후순위로 둔다.

- 첨부파일 전체 다운로드
- AI 자격조건 파싱
- 추천 색인 별도 materialized table
- Airflow에서 DB 직접 적재
- 복잡한 운영자 재처리 UI

## 관련 문서

- [공고 추천 도메인과 데이터 적재 흐름](../domain/bid-notice-recommendation-flow.md)
- [공고 도메인](../domain/bid-notice.md)
- [Source Payload 정책](source-payload-policy.md)
- [ADR-0001 Airflow를 수집 경로로 사용](../decisions/ADR-0001-use-airflow-for-collection.md)
- [ADR-0003 Source Payload 부분 성공 처리](../decisions/ADR-0003-source-payload-partial-success.md)
- [ADR-0004 Source Payload 상태명 통일](../decisions/ADR-0004-source-payload-status-language.md)

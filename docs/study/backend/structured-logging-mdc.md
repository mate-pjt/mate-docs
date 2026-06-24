# 구조화 로깅과 MDC

## 1. 왜 공부했나

Mate는 Airflow 수집, backend ingest, 정규화, 추천 API처럼 여러 단계가 이어지는 흐름이 많다.

장애가 발생했을 때 한 요청이나 한 수집 batch가 어떤 경로로 흘렀는지 추적할 수 있어야 한다.

## 2. 한 줄 정의

구조화 로깅은 로그를 JSON 같은 기계가 읽기 쉬운 형태로 남기는 방식이고, MDC는 현재 thread/request에 traceId 같은 공통 컨텍스트를 붙여 로그에 자동 포함시키는 기술이다.

## 3. 전체 흐름

```mermaid
flowchart LR
    A["HTTP Request"] --> B["Filter/Interceptor"]
    B --> C["traceId 생성 또는 수신"]
    C --> D["MDC에 traceId 저장"]
    D --> E["Service/Repository 로그"]
    E --> F["JSON 로그 출력"]
    F --> G["로그 수집기<br/>ELK/Datadog/Grafana"]
```

## 4. 핵심 이해

일반 문자열 로그는 사람이 읽기 쉽지만, 운영 환경에서 검색/집계하기 어렵다.

JSON 구조화 로그는 `traceId`, `requestKey`, `payloadId`, `status`, `durationMs` 같은 필드를 분리해서 저장할 수 있다.

MDC는 로그 호출마다 `traceId`를 직접 넘기지 않아도 현재 실행 컨텍스트의 값을 로그 패턴에 자동 포함시키는 데 사용한다.

## 5. Mate 적용

Mate에서 중요한 로그 필드 후보:

- `traceId`
- `requestKey`
- `sourcePayloadId`
- `bidNtceNo`
- `bidNtceOrd`
- `operation`
- `status`
- `durationMs`

Airflow에서 backend ingest API를 호출할 때 request key나 correlation id를 함께 넘기면, Airflow task 로그와 backend 로그를 연결하기 쉬워진다.

## 6. 주의점

민감정보를 로그에 남기면 안 된다.

사업자등록번호, 이메일, 전화번호, API token, 원본 payload의 민감 필드는 마스킹하거나 제외해야 한다.

비동기 처리에서는 thread가 바뀌기 때문에 MDC가 자동 전파되지 않을 수 있다. executor 설정에서 MDC 전파가 필요한지 확인해야 한다.

## 7. 면접 답변

"운영에서 중요한 것은 에러가 발생했다는 사실보다 어떤 요청과 어떤 batch에서 발생했는지 추적할 수 있는 것입니다. 그래서 traceId, requestKey, payloadId 같은 값을 구조화 로그 필드로 남기고, MDC를 통해 같은 요청의 로그를 연결하는 방식을 고려했습니다."

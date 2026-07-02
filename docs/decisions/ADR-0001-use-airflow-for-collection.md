# ADR-0001 Airflow를 수집 경로로 사용

## 상태

Accepted

## 배경

나라장터 데이터 수집은 정기 실행, 실패 재시도, 단계별 상태 확인, 향후 첨부파일/AI 파싱 확장이 필요하다.

Spring scheduler만으로도 초기 구현은 가능하지만, 작업이 늘어나면 운영 관점에서 한계가 커진다.

## 결정

주 수집 경로는 Airflow로 둔다.

Spring backend는 원본 저장과 도메인 정규화를 담당한다.

원본 저장과 정규화 실행은 분리한다.

Airflow는 나라장터 API를 호출해 원본 payload를 backend ingest API로 전달하고, backend가 원본 저장을 완료하면 별도의 정규화 API를 명시적으로 호출한다.

Spring backend는 ingest API 요청 안에서 정규화를 끝까지 수행하지 않는다. 또한 장기 운영 기준으로는 원본 저장 직후 Spring 내부 이벤트가 자동으로 정규화를 시작하는 구조보다, Airflow DAG에 `collect -> ingest -> normalize -> enrich` 단계가 드러나는 구조를 우선한다.

## 결과

- `mate-pipelines`가 Airflow DAG를 관리한다.
- `mate-backend`는 source payload ingest API와 process API, 정규화 로직을 제공한다.
- Airflow DAG에서 원본 저장과 정규화 완료 여부를 각각 관찰할 수 있다.
- 면허제한, 참가가능지역, 기초금액 같은 후속 수집은 공고 정규화 완료 이후 실행한다.
- 기존 Spring scheduler는 필요하면 feature flag로 끌 수 있게 한다.

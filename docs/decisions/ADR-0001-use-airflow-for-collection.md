# ADR-0001 Airflow를 수집 경로로 사용

## 상태

Accepted

## 배경

나라장터 데이터 수집은 정기 실행, 실패 재시도, 단계별 상태 확인, 향후 첨부파일/AI 파싱 확장이 필요하다.

Spring scheduler만으로도 초기 구현은 가능하지만, 작업이 늘어나면 운영 관점에서 한계가 커진다.

## 결정

주 수집 경로는 Airflow로 둔다.

Spring backend는 원본 저장과 도메인 정규화를 담당한다.

## 결과

- `mate-pipelines`가 Airflow DAG를 관리한다.
- `mate-backend`는 ingest API와 정규화 로직을 제공한다.
- 기존 Spring scheduler는 필요하면 feature flag로 끌 수 있게 한다.

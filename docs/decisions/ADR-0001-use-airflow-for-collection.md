# ADR-0001 Airflow를 수집 경로로 사용

## 상태

Accepted. 정규화 실행 방식은 [ADR-0006](ADR-0006-backend-owned-async-source-payload-processing.md)에서 일부 대체했다.

## 배경

나라장터 데이터 수집은 정기 실행, 실패 재시도, 단계별 상태 확인, 향후 첨부파일/AI 파싱 확장이 필요하다.

Spring scheduler만으로도 초기 구현은 가능하지만, 작업이 늘어나면 운영 관점에서 한계가 커진다.

## 결정

주 수집 경로는 Airflow로 둔다.

Spring backend는 원본 저장과 도메인 정규화를 담당한다.

원본 저장과 정규화 실행은 분리한다.

초기 결정에서는 Airflow가 별도 정규화 API를 호출하도록 했지만, 원본 종류 증가와 backend 다중 인스턴스 복구를 고려해 ADR-0006에서 backend 공통 Job 기반 비동기 처리로 변경했다.

## 결과

- `mate-pipelines`가 Airflow DAG를 관리한다.
- `mate-backend`는 source payload ingest API, 공통 processing Job과 정규화 로직을 제공한다.
- Airflow DAG에서 원본 전달과 backend readiness를 각각 관찰할 수 있다.
- 면허제한, 참가가능지역, 기초금액 같은 후속 수집은 공고 정규화 완료 이후 실행한다.
- 기존 Spring scheduler는 필요하면 feature flag로 끌 수 있게 한다.

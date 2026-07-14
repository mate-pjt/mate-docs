# ADR-0006 Backend 비동기 Source Payload 처리 Job 사용

## 상태

Accepted

## 배경

ADR-0001에서는 Airflow가 원본 저장 뒤 backend process API를 명시적으로 호출하는 흐름을 선택했다. 초기에는 DAG에서 수집과 정규화 단계를 구분하기 쉽다는 장점이 있었다.

하지만 공고 목록, 면허제한, 참가가능지역, 업종, 기초금액으로 원본 종류가 늘면서 다음 문제가 생겼다.

- Airflow가 backend 내부 처리 시작 방법까지 알아야 한다.
- API 종류마다 process task와 상태 해석이 반복된다.
- backend 처리 중 서버가 종료됐을 때 Airflow 재시도만으로 안전한 복구를 보장하기 어렵다.
- 여러 backend 인스턴스의 작업권 선점과 오래된 worker 차단은 결국 backend DB 상태를 기준으로 해야 한다.
- 각 원본 테이블에 동일한 처리 상태와 복구 코드를 복제하게 된다.

## 결정

Airflow는 나라장터 API 호출과 원본 전달을 담당한다.

Backend는 원본 ingest commit 이후 공통 processing Job을 비동기로 처리한다.

```text
Airflow: collect -> ingest -> readiness polling -> operation complete
Backend: Job + 원본 저장 -> async claim -> normalize -> result/status commit -> recovery
```

도메인 원본 테이블은 분리해서 유지한다. 처리 상태, 작업권, 재시도와 readiness 집계는 `nara_source_payload_processing_jobs`에서 공통 관리한다.

Airflow는 backend process API를 직접 호출하지 않는다. readiness API를 통해 pending과 실패 여부를 확인한다.

이 결정은 ADR-0001의 `Airflow가 별도 process API를 호출한다`는 부분을 대체한다. Airflow를 주 수집 경로로 사용한다는 결정은 그대로 유지한다.

## 결과

- backend 내부 장애 복구가 Airflow 재실행 여부와 분리된다.
- 다중 backend 인스턴스가 DB 조건부 UPDATE와 processing token으로 작업권을 안전하게 관리한다.
- 새 원본 종류를 추가할 때 공통 coordinator와 recovery를 재사용한다.
- Airflow UI에는 ingest와 readiness/complete 단계가 보이고, backend 세부 처리 상태는 readiness 응답과 운영 지표로 확인한다.
- backend는 bounded queue와 DB recovery를 함께 사용한다.
- 참가가능지역부터 적용하고 기존 원본 종류는 후속 이슈로 순차 이전한다.

## 관련 문서

- [나라장터 원본 처리 Job 아키텍처](../architecture/nara-source-payload-processing-jobs.md)
- [Airflow 수집 결정](ADR-0001-use-airflow-for-collection.md)
- [Window Collection Run 결정](ADR-0005-window-collection-run-pattern.md)

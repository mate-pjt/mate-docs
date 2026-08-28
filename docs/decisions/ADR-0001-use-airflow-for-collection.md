# ADR-0001 Airflow를 주 수집 오케스트레이터로 사용

## 상태

Accepted

[ADR-0006](ADR-0006-backend-owned-async-source-payload-processing.md)이 원본 접수 이후의 정규화 실행 방식을 구체화한다. Airflow를 주 수집 경로로 사용한다는 결정은 그대로 유지된다.

## 맥락과 문제

Mate는 나라장터의 여러 API를 정기적으로 호출한다. 한 번의 수집에도 조회 시간 범위 결정, 여러 페이지 조회, 실패 재시도, 선후 작업 연결과 과거 기간 재수집이 필요하다.

Airflow는 이런 여러 단계 작업을 일정과 의존관계에 따라 실행하는 워크플로 오케스트레이터다. Airflow의 **DAG**는 실행할 작업과 작업 사이의 선후관계를 표현한 그래프다. 여기서 **백필(backfill)**은 이미 지난 시간 범위를 다시 수집하는 실행을 뜻한다.

Spring Backend의 단순 스케줄러도 일정한 간격으로 메서드를 호출할 수 있다. 그러나 긴 외부 API 작업 전체를 사용자 API 서버 안에서 운영하면 다음 책임이 섞인다.

- 사용자 요청을 안정적으로 처리하는 책임
- 외부 API 호출량과 페이지 순서를 제어하는 책임
- 실패한 수집 구간을 다시 실행하고 진행 상황을 관찰하는 책임
- 수집한 원본을 Mate 도메인 데이터로 해석하고 저장하는 책임

반대로 Airflow가 Mate의 애플리케이션 DB에 직접 쓰면 작업 실행은 단순해 보이지만, 데이터베이스 스키마와 도메인 규칙의 소유권이 두 저장소로 나뉜다.

## 검토한 대안

### Spring Scheduler가 수집 전체를 소유

배포 구성요소가 적고 짧은 정기 호출에는 단순하다. 하지만 페이지가 많고 재시도·백필·수동 복구가 필요한 수집에서는 API 서버의 생명주기와 배치 작업의 생명주기가 결합된다.

### Airflow가 수집하고 애플리케이션 DB에 직접 기록

중간 HTTP 호출을 줄일 수 있다. 대신 Airflow가 Backend 테이블과 정규화 규칙을 알아야 하며, 스키마 변경과 데이터 제약을 두 코드베이스에서 함께 맞춰야 한다.

### Airflow가 수집을 조율하고 Backend API에 원본을 전달

워크플로 운영과 도메인 저장 책임을 분리할 수 있다. 대신 두 서비스 사이의 API 계약, 인증, timeout과 장애 처리가 필요하다.

## 결정

나라장터의 정기 대량 수집과 백필은 `mate-pipelines`의 Airflow DAG가 조율한다.

Airflow는 다음을 소유한다.

- 실행 시간과 조회 window 결정. **Window**는 외부 API에 요청할 시작 시각과 종료 시각의 범위다.
- 나라장터 API 호출과 pagination. **Pagination**은 큰 응답을 페이지로 나누어 끝까지 조회하는 방식이다.
- 외부 호출 재시도, 백필과 수동 복구 흐름
- 페이지 전달 순서, 작업 의존관계와 실행 상태 관찰
- Backend의 readiness 확인과 operation 완료 또는 실패 알림

Backend는 다음을 소유한다.

- 한 번의 수집 묶음과 그 안의 작업 상태
- 원본 응답인 Source Payload 보존. **Source Payload**는 외부 API에서 받은 원본 응답 묶음이다.
- 원본을 서비스 데이터로 바꾸는 정규화와 DB 스키마
- 원본 처리 재시도·복구와 공고별 보강 상태
- 사용자 조회와 추천이 사용하는 데이터 모델

Airflow는 Mate 애플리케이션 테이블에 직접 쓰지 않고 내부 ingest API로 원본을 전달한다. **Ingest**는 원본을 Backend에 접수하는 단계다. Ingest 성공은 원본과 처리 Job이 안전하게 접수됐다는 뜻이지 정규화 완료를 뜻하지 않는다. Backend가 commit 이후 비동기로 처리하며, Airflow는 **readiness** API로 아직 처리 중인 원본이 있는지 확인한다. **Operation**은 한 run 안의 공고 목록, 면허제한 같은 이름 있는 수집 작업이다.

Airflow의 XCom에는 원본 JSON을 보존하지 않는다. **XCom**은 Airflow task 사이에 작은 값을 전달하는 기능이다. 다음 페이지를 계산하는 수량과 식별 정보만 전달하고, 원본의 장기 보존은 Backend가 담당한다.

Backend 내부의 DB Job 복구나 제품 업무용 스케줄러는 이 결정과 충돌하지 않는다. 이 ADR이 Airflow에 맡기는 범위는 나라장터 외부 API 수집 워크플로다.

## 결과와 트레이드오프

좋아지는 점:

- 정기 수집, 백필과 수동 복구를 사용자 API 처리와 분리해 관찰할 수 있다.
- 나라장터 호출 규칙은 Pipelines에, 도메인 해석과 저장 규칙은 Backend에 모인다.
- 같은 Source Payload가 재전달돼도 Backend의 멱등 계약으로 중복 반영을 막을 수 있다. **멱등**은 같은 논리 요청을 다시 실행해도 결과가 불필요하게 중복되지 않는 성질이다.
- 외부 API 호출 실패와 Backend 정규화 실패를 서로 다른 단계로 구분할 수 있다.

감수하는 점:

- Airflow 자체를 배포하고 관찰해야 한다.
- Airflow와 Backend 사이의 내부 인증, API 버전, timeout과 재시도 의미를 함께 관리해야 한다.
- 한 번의 DAG 성공만으로 데이터가 완전하다고 판단할 수 없으므로 readiness와 operation 완료 계약이 필요하다.

## 검증과 근거

- 현재 정기 수집 DAG는 시간 window를 만들고, 나라장터 응답을 페이지별로 Backend에 전달하며, readiness sensor를 거쳐 operation을 완료한다.
- DAG 구조 검증은 페이지 전달이 readiness를 우회하지 않는지, 대기 작업이 실행 자리를 계속 차지하지 않는지, 동일 DAG를 반복 해석해도 구조가 같은지를 확인한다.
- Backend는 collection run, Source Payload ingest, readiness와 operation 완료·실패 API를 제공하며 원본 처리 상태를 DB에서 집계한다.
- 현재 파이프라인은 원본 JSON 대신 페이지 수와 식별 정보만 XCom에 남기도록 검증한다.

## 관련 문서

- [나라장터 수집 Runtime 개요](../runtime/collection/overview.md)
- [Source payload 처리](../runtime/collection/source-payload-processing.md)
- [ADR-0005 Window 기반 수집과 Collection Run 사용](ADR-0005-window-collection-run-pattern.md)
- [ADR-0006 Backend 소유 비동기 Source Payload 처리 Job 사용](ADR-0006-backend-owned-async-source-payload-processing.md)

# Mate LLM Wiki

> Mate는 시공업체가 자기 조건에 맞는 나라장터 공고를 추천받고, 이후 분석업체 매칭과 전자계약까지 확장하는 서비스를 목표로 한다.

이 파일은 사람과 LLM이 프로젝트 맥락을 빠르게 잡기 위한 진입점이다.

## 기능 개발 뒤 문서를 고쳐야 하는가?

최종 diff의 장기 문서 영향을 판단할 때는 [Engineering 문서 작성 가이드](docs/engineering/documentation.md)의 `기능 완료 시 Wiki Update Check`를 먼저 적용한다. 그다음 이 라우터에서 질문과 가장 가까운 기존 문서 1~2개만 골라 실제 코드·테스트와 대조한다. 모든 README와 문서를 차례로 읽지 않는다.

기능, endpoint, 화면, DAG나 provider가 추가됐다는 사실만으로 문서를 만들지 않는다. 기본 판정은 `NOT_REQUIRED`이며, 기존 장기 문서가 틀려지거나 여러 기능·저장소가 오래 공유해야 할 지식이 새로 생긴 경우에만 갱신한다.

## 먼저 읽을 문서

- [프로젝트 전체 지도](docs/00-project-map.md)
- [공고 도메인](docs/domain/bid-notice.md)
- [공고 추천 도메인과 데이터 적재 흐름](docs/domain/bid-notice-recommendation-flow.md)
- [참가가능지역과 지역 이력 도메인](docs/domain/participation-region.md)
- [업종 마스터 도메인](docs/domain/industry-master.md)
- [공고 면허제한 도메인](docs/domain/bid-notice-license-limit.md)
- [공고 기초금액과 A값 도메인](docs/domain/bid-notice-base-amount.md)
- [업체 정보와 외부 데이터](docs/domain/company-profile-data.md)
- [Repo 구조와 역할](docs/architecture/repo-structure.md)
- [Airflow 데이터 파이프라인](docs/architecture/data-pipeline-airflow.md)
- [Backend jOOQ 정책](docs/architecture/backend-jooq.md)
- [사용자 알림 실시간 변경 신호](docs/architecture/account-notification-realtime.md)
- [Source Payload 정책](docs/architecture/source-payload-policy.md)
- [나라장터 원본 처리 Job 아키텍처](docs/architecture/nara-source-payload-processing-jobs.md)
- [기초금액 비동기 처리와 운영 흐름](docs/architecture/base-amount-processing.md)
- [Linear 작업 관리 정책](docs/architecture/linear-work-tracking.md)
- [LLM Wiki 운영체계](docs/architecture/llm-wiki-operating-system.md)
- [Context Budget Policy](docs/architecture/context-budget-policy.md)
- [Workflow Preflight Policy](docs/architecture/workflow-preflight-policy.md)
- [Test Workflow Matrix Guide](docs/architecture/test-workflow-matrix-guide.md)
- [Agent Eval Checks](docs/architecture/agent-eval-checks.md)
- [도메인 문서 작성 가이드](docs/architecture/domain-document-writing-guide.md)
- [Feature Notes](docs/features/README.md)
- [Engineering Guides](docs/study/README.md)

## 중요한 결정

- [ADR-0001 Airflow를 수집 경로로 사용](docs/decisions/ADR-0001-use-airflow-for-collection.md)
- [ADR-0002 JPA 대신 jOOQ 사용](docs/decisions/ADR-0002-use-jooq-instead-of-jpa.md)
- [ADR-0003 Source Payload 부분 성공 처리](docs/decisions/ADR-0003-source-payload-partial-success.md)
- [ADR-0004 Source Payload 상태명 통일](docs/decisions/ADR-0004-source-payload-status-language.md)
- [ADR-0005 Window 기반 보강 수집과 Collection Run 사용](docs/decisions/ADR-0005-window-collection-run-pattern.md)
- [ADR-0006 Backend 비동기 Source Payload 처리 Job 사용](docs/decisions/ADR-0006-backend-owned-async-source-payload-processing.md)
- [ADR-0007 A 구성항목 정의를 테이블과 승인 절차로 관리](docs/decisions/ADR-0007-a-value-component-governance.md)

## 현재 작업 상태

현재 해야 할 일, 진행 상태, 담당, 다음 액션은 Linear에서 관리한다.

LLM Wiki에는 Linear issue를 이해하는 데 필요한 도메인/아키텍처/결정/학습 문서만 남긴다.

## 반복 방지 기록

- [Lessons Index](docs/lessons/README.md)
- [Long Transaction 알림 설계 메모](docs/lessons/long-transaction-notification.md)
- [Kotlin compiler daemon과 Gradle JVM의 메모리 경계](docs/lessons/kotlin-compiler-daemon-heap-boundary.md)
- [Testcontainers와 여러 Gradle JVM의 Docker 자원 경합](docs/lessons/testcontainers-cross-process-contention.md)

## 기능/기술 가이드

- [나라장터 공고 수집부터 추천 데이터까지](docs/features/data/nara-bid-collection-lifecycle.md)
- [지역 기준 데이터 파이프라인](docs/features/data/region-reference-pipeline.md)
- [Source Payload Normalization](docs/features/backend/source-payload-normalization.md)
- [jOOQ와 JDBC Driver](docs/study/backend/jooq-and-jdbc-driver.md)
- [Testcontainers 작동 원리](docs/study/backend/testcontainers.md)
- [구조화 로깅과 MDC](docs/study/backend/structured-logging-mdc.md)
- [DB 기반 작업 선점과 복구](docs/study/backend/database-work-claim-and-recovery.md)

## 참고한 LLM Wiki 자료

- [LLM Wiki 영상 노트](docs/references/llm-wiki-video-notes.md)
- [Industry Reference Snapshots](docs/references/industry/README.md)

## 기록 원칙

- Linear는 PR slice의 현재 상태와 다음 행동을 기록한다.
- Git commit과 PR은 실제 변경, 검증 결과, review finding 처리 근거를 기록한다.
- LLM Wiki는 반복해서 참조할 도메인 지식, 설계 이유, 운영 정책을 기록한다.
- 같은 혼동이나 실패가 반복되거나 보안·데이터 손상 위험이 드러나면 `docs/lessons`에서 workflow rule 또는 eval 후보로 승격한다.
- `docs/features`는 기능 목적, 요구사항 해석, 핵심 설계, 테스트 전략, 운영 고려를 담는다.
- `docs/study`는 서비스 유지보수에 필요한 기술 개념, 내부 동작과 운영·디버깅 가이드를 담는다.

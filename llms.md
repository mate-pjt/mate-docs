# Mate 문서 라우터

> Mate는 공공 입찰에 참여하는 기업이 자기 조건에 맞는 나라장터 공고를 찾고 검토하도록 돕는 서비스다.

이 파일은 사람과 AI agent가 질문에 맞는 문서만 빠르게 찾기 위한 진입점이다. 모든 문서를 차례대로 읽는 목차가 아니다.

## 먼저 적용할 원칙

- 진행 상태, 우선순위, 담당자, 작업 순서와 진행률을 묻는다면 Linear를 본다.
- 실제 동작과 API 계약을 묻는다면 소유 repo의 코드, 테스트와 설정을 본다.
- repo 안에서 지켜야 할 workflow를 묻는다면 그 repo의 `AGENTS.md`를 본다.
- 제품 의미, 시스템 경계, 결정 이유와 반복되는 운영 문제를 묻는다면 이 저장소의 문서를 본다.
- 문서와 코드가 다르면 현재 코드를 확인하고, 불일치를 별도 문제로 다룬다. 문서만 보고 구현 상태를 추정하지 않는다.

### 기능 개발 뒤 문서를 고쳐야 하는가?

최종 diff의 장기 문서 영향을 판단할 때는 [Engineering 문서 작성 가이드](docs/engineering/documentation.md)의 `기능 완료 시 Wiki Update Check`를 먼저 적용한다. 그다음 이 라우터에서 질문과 가장 가까운 기존 문서 1~2개만 골라 실제 코드·테스트와 대조한다. 모든 README와 문서를 차례로 읽지 않는다.

기능, endpoint, 화면, DAG나 provider가 추가됐다는 사실만으로 문서를 만들지 않는다. 기본 판정은 `NOT_REQUIRED`이며, 기존 장기 문서가 틀려지거나 여러 기능·저장소가 오래 공유해야 할 지식이 새로 생긴 경우에만 갱신한다.

## 1분 안에 전체 맥락 잡기

1. [시스템 전체 구조](docs/overview/system-overview.md): backend, Airflow, OCR, 웹, 저장소와 외부 API가 어떻게 연결되는지 설명한다.
2. [Mate 용어집](docs/overview/terminology.md): 같은 말을 같은 의미로 쓰기 위한 짧은 정의를 제공한다.

## 질문별 경로

### Mate가 어떤 제품이고 무엇으로 구성되는가?

[시스템 전체 구조](docs/overview/system-overview.md)를 먼저 읽는다. 이 문서의 Container 그림과 저장소 책임 표가 repo 위치와 책임 경계의 기준이다.

`mate-backend`, `mate-pipelines`, `mate-ai`, `mate-admin`, 별도 소유 `mate-frontend`, 통합 참고용 `mate-web-reference`, 로컬 도구 `mate-control-macos`, PostgreSQL, S3/MinIO, Google OAuth, 나라장터·공공 API의 관계는 시스템 전체 구조에서 찾는다.

### 낯선 Mate 또는 입찰 용어가 무엇을 뜻하는가?

공통 정의는 [Mate 용어집](docs/overview/terminology.md)에서 찾는다. 더 깊은 업무 규칙은 아래 문서로 이동한다.

- 공고의 기본 구조와 식별 방식: [입찰공고 도메인 개요](docs/domain/bid/overview.md)
- 분류가 0개·1개·여러 개인 목록 행: [입찰분류와 목록 행](docs/domain/bid/classification-and-list-rows.md)
- 공고 찾기, 개인 필터와 관련 공고: [공고 찾기와 관련 공고](docs/domain/bid/matching-and-related-notices.md)
- 참가 가능 지역과 지역 이력: [참가가능지역](docs/domain/bid/participation-region.md)
- 업종·면허와 AND/OR 조건: [업종과 면허 제한](docs/domain/bid/industry-and-license.md)
- 기초금액, A값과 개찰·낙찰 결과: [입찰 금액과 개찰·낙찰 결과](docs/domain/bid/amounts-and-results.md)
- 계정과 Google 로그인 identity: [인증 도메인 문서 안내](docs/domain/auth/README.md)
- 회사 프로필·등록·소속·권한·합치기: [회사 도메인 문서 안내](docs/domain/company/README.md)
- 공고 알림·마감 간격·맞춤 이메일·관리자 직접 알림: [알림과 맞춤 공고 이메일](docs/domain/notification/overview.md)

### 사용자 API나 데이터가 끝까지 어떻게 흐르는가?

업무 의미는 domain, 외부 요청·응답은 API, 여러 프로세스의 실행 순서는 Runtime 문서에서 찾는다.

- 나라장터 수집 실행의 전체 흐름: [나라장터 수집 Runtime 개요](docs/runtime/collection/overview.md)
- 개찰·낙찰 결과가 들어오는 과정: [개찰·낙찰 결과 수집](docs/runtime/collection/bid-results.md)
- 지역 기준정보의 생성·적용 경계: [지역 기준정보 운영](docs/runtime/reference-data/regions.md)
- 공고를 조회하는 API 관점: [입찰공고 공개 API](docs/api/bid-notices.md)
- 알림을 켠 공고를 관리하는 API 관점: [공고 알림 관리 API](docs/api/bid-notice-alerts.md)
- 원본 데이터를 도메인 데이터로 바꾸는 과정: [Source payload 처리](docs/runtime/collection/source-payload-processing.md)
- 사용자 알림 변경을 여러 서버와 브라우저에 전달하는 과정: [사용자 알림 실시간 변경 신호](docs/architecture/account-notification-realtime.md)
- Google 로그인 브라우저 왕복과 세션: [Google 브라우저 로그인 Runtime](docs/runtime/auth/google-browser-login.md)
- 사업자등록증명 업로드부터 회사 인증까지: [회사 등록 검증 Runtime](docs/runtime/verification/company-registration.md)

문서는 업무 의미와 실행 경계를 설명한다. 정확한 필드와 실제 동작을 판단할 때는 반드시 해당 repo의 코드와 테스트를 함께 본다.

### 외부 데이터 수집, 원본 보존과 비동기 처리를 이해하려는가?

질문에 가장 가까운 경로만 읽는다.

- Airflow와 Backend가 나누어 맡는 수집 흐름: [나라장터 수집 Runtime 개요](docs/runtime/collection/overview.md)
- 원본 payload를 보존하고 처리하는 계약: [Source payload 처리](docs/runtime/collection/source-payload-processing.md)
- 처리 실패를 복구하고 완료를 판단하는 방법: [Source payload 복구와 readiness](docs/runtime/collection/recovery-and-readiness.md)
- 기초금액을 포함한 공고 보강 흐름: [공고 보강 수집 operation](docs/runtime/collection/enrichment-operations.md)

### Backend 배포 때문에 수집을 멈추고 다시 시작해야 하는가?

[중단이 필요한 Backend 배포](docs/runtime/deployment/backend-maintenance.md)에서 정책·도구가 설치된 환경의 배포 방식 선택, 수집 정지·서버 교체·원래 상태 복원 순서와 실패 경계를 읽는다. 최초 서버 도구 설치와 코드 검증, 실제 운영 적용은 따로 확인한다.

### 왜 이 기술이나 처리 방식을 선택했는가?

결정의 이유가 필요할 때만 관련 ADR을 읽는다. 전체 목록과 ADR 작성 기준은 [설계 결정 안내](docs/decisions/README.md)에 있다.

- 수집을 Airflow가 담당하는 이유: [ADR-0001](docs/decisions/ADR-0001-use-airflow-for-collection.md)
- backend 데이터 접근에 jOOQ를 쓰는 이유: [ADR-0002](docs/decisions/ADR-0002-use-jooq-instead-of-jpa.md)
- 일부 데이터만 성공했을 때의 처리와 상태 언어: [ADR-0003](docs/decisions/ADR-0003-source-payload-partial-success.md), [ADR-0004](docs/decisions/ADR-0004-source-payload-status-language.md)
- 반복 수집 범위와 실행 기록을 관리하는 방식: [ADR-0005](docs/decisions/ADR-0005-window-collection-run-pattern.md)
- 원본 처리를 backend 비동기 job이 맡는 이유: [ADR-0006](docs/decisions/ADR-0006-backend-owned-async-source-payload-processing.md)
- A값 구성항목을 승인 가능한 기준으로 관리하는 이유: [ADR-0007](docs/decisions/ADR-0007-a-value-component-governance.md)

### 장애, 성능 저하나 반복되는 실수를 조사하는가?

[Lessons Index](docs/lessons/README.md)에서 증상과 관련된 기록을 찾는다. lesson은 과거 사건의 회고가 아니라 원인, 탐지 방법과 재발 방지 원칙을 설명한다. 실제 장애 상태와 로그는 운영 환경에서 확인한다.

### 작업 관리나 agent workflow의 기준이 필요한가?

- 현재 작업과 장기 문서의 책임 경계: [작업 관리와 정보의 소유권](docs/engineering/work-management.md)
- design·implement·test·review·inspect의 역할: [Agent workflow 이해하기](docs/engineering/agent-workflow.md)
- 문서를 새로 쓰거나 고칠 때: [Engineering 문서 작성 가이드](docs/engineering/documentation.md)
- 실제 수집 코드를 학습할 때: [Airflow → Backend 코드 학습 가이드](docs/study/mate-airflow-backend-code-study-guide.md)

이 문서들은 공통 원칙을 제공한다. 명령, 승인 gate와 repo별 제약은 작업 대상 repo의 `AGENTS.md`가 우선한다.

## 출처를 판단하는 기준

| 알고 싶은 것 | 우선 확인할 곳 |
| --- | --- |
| 지금 무엇을 하고 있으며 다음 일이 무엇인가 | Linear |
| 실제로 실행되는 동작과 계약은 무엇인가 | 소유 repo의 코드·테스트·설정 |
| 해당 repo에서 어떻게 작업해야 하는가 | 해당 repo의 `AGENTS.md` |
| 용어와 업무 규칙은 무엇인가 | `docs/overview`, `docs/domain` |
| 시스템과 repo의 책임은 어디서 나뉘는가 | `docs/overview`, `docs/architecture` |
| 외부 API가 제공하는 계약은 무엇인가 | `docs/api` |
| 여러 프로세스가 어떤 순서와 상태로 움직이는가 | `docs/runtime` |
| 왜 그 방식을 선택했는가 | `docs/decisions` |
| 같은 실패를 어떻게 막는가 | `docs/lessons` |

문서의 날짜나 문장만으로 현재 구현 상태, 작업 순서 또는 진행률을 만들지 않는다. 그런 질문은 Linear와 실제 코드를 확인한 뒤 답한다.

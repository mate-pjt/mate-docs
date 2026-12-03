# Mate Docs

Mate는 공공 입찰에 참여하는 기업이 자기 조건에 맞는 나라장터 공고를 찾고 검토하도록 돕는 서비스입니다. 이 저장소는 Mate를 만드는 사람과 운영하는 사람, AI agent가 함께 읽는 공유 지식 저장소입니다.

여기에는 오래 유지할 제품 맥락, 도메인 지식, 시스템 구조, repo 간 계약, 실행 흐름과 API 계약, 설계 결정과 운영 교훈을 기록합니다. 진행 중인 일의 상태, 우선순위, 담당자, 작업 순서와 진행률은 Linear가 원천입니다.

## 처음 읽을 두 문서

1. [시스템 전체 구조](docs/overview/system-overview.md)에서 서비스와 외부 시스템이 어떻게 연결되는지 봅니다.
2. [Mate 용어집](docs/overview/terminology.md)에서 제품·입찰·시스템 용어의 뜻을 확인합니다.

사람이나 AI agent라면 [질문별 문서 라우터](llms.md)에서 지금 궁금한 질문의 진입점을 찾을 수 있습니다.

## 시스템 한눈에 보기

| 구성요소 | 하는 일 |
| --- | --- |
| `mate-backend` | 핵심 도메인 규칙을 적용하고 API와 데이터 저장·조회 기능을 제공합니다. |
| `mate-pipelines` | Airflow로 나라장터와 공공 API 데이터를 정해진 흐름에 따라 수집하고 처리합니다. |
| `mate-ai` | FastAPI 기반 OCR 서비스로 문서에서 필요한 내용을 읽어 냅니다. |
| `mate-admin` | 운영자가 서비스와 데이터를 관리하는 화면을 제공합니다. |
| `mate-frontend` | 사용자가 이용하는 제품 화면입니다. 별도 소유 repo로 관리합니다. |
| `mate-web-reference` | 여러 웹 구성요소를 함께 이해할 때 보는 통합 참고용 repo입니다. |
| `mate-control-macos` | 개발·운영 중 로컬 Mac에서 사용하는 제어 도구입니다. |
| PostgreSQL | 정규화된 서비스 데이터를 저장합니다. |
| S3 / MinIO | 원본 파일과 처리 대상 파일 같은 객체 데이터를 저장합니다. |
| Google OAuth | 사용자의 Google 계정 로그인을 처리합니다. |
| 나라장터 / 공공 API | 공고와 기준정보를 제공하는 외부 데이터 원천입니다. |

구성요소 사이의 책임과 데이터 흐름은 [시스템 전체 구조](docs/overview/system-overview.md)를 기준으로 확인하세요.

## 독자별 읽는 순서

### 개발자

먼저 시스템 전체 구조와 용어집을 읽습니다. 관련 [도메인 문서](docs/domain/), [Runtime](docs/runtime/README.md)과 [API 문서](docs/api/README.md)를 읽은 뒤, 필요한 아키텍처 문서와 ADR로 결정 배경을 확인합니다. 실제 동작은 소유 repo의 코드와 테스트가 기준이며, 작업 규칙은 그 repo의 `AGENTS.md`를 따릅니다.

### 기획자

시스템 전체 구조와 용어집으로 제품 범위와 공통 언어를 맞춥니다. 필요한 [도메인 문서](docs/domain/)와 [API 문서](docs/api/README.md)에서 업무 규칙과 사용자 흐름을 확인하세요. 진행 상태와 다음 작업은 Linear에서 확인합니다.

### 운영자

시스템 전체 구조에서 장애 영향 범위를 먼저 파악합니다. 관련 [Runtime](docs/runtime/README.md)과 아키텍처 문서에서 정상 흐름과 시스템 경계를 확인하고, [Lessons](docs/lessons/README.md)에서 이미 알려진 실패 조건과 예방 방법을 찾으세요. 실제 배포 상태와 운영 작업은 해당 운영 시스템과 Linear를 기준으로 판단합니다.

### AI agent

[llms.md](llms.md)의 질문별 경로에서 필요한 문서를 고릅니다. 시스템 전체 구조와 용어집을 공통 맥락으로 사용하고, 작업 대상 repo의 `AGENTS.md`와 코드·테스트를 직접 확인하세요. 오래된 문서에서 진행 상태를 추정하지 말고 Linear issue를 기준으로 삼습니다.

## 정보는 어디에 남기는가

- Linear: 진행 상태, 우선순위, 담당자, 작업 순서, 다음 행동
- 각 repo의 코드·테스트·설정: 실제 구현과 실행 계약
- 각 repo의 `AGENTS.md`: 그 repo에서 지켜야 할 작업 규칙
- `mate-docs`: 반복해서 참고할 도메인 지식, 시스템 구조, 기능 해설, 결정 이유, 운영 교훈
- Git commit과 PR: 실제 변경 내용과 검증·리뷰 근거

## 문서 영역

- [시스템 개요와 공통 용어](docs/overview/system-overview.md)
- [도메인](docs/domain/README.md): 나라장터, 공고, 업체, 자격조건 같은 업무 지식
- [Runtime](docs/runtime/README.md): 여러 repo와 프로세스가 실제 실행 중 협력하는 순서, 상태와 복구 규칙
- [API](docs/api/README.md): 사용자·관리자 API가 제공하는 외부 계약과 데이터 흐름
- [Architecture](docs/architecture/README.md): 특정 기술과 코드 계층의 장기 책임 경계
- [Engineering](docs/engineering/README.md): 작업 정보의 원천, agent workflow와 문서 작성 원칙
- [Decisions](docs/decisions/README.md): 중요한 기술·운영 결정의 배경과 결론
- [Lessons](docs/lessons/README.md): 반복되는 문제의 원인, 탐지 방법과 재발 방지 원칙
- [업종 기준정보](docs/references/industry/README.md): 공유 문서를 뒷받침하는 외부 자료와 기준정보
- [Outputs](outputs/README.md): 재생성 가능한 조사·분석 결과와 산출물

중요한 결정을 찾거나 새 결정 문서를 써야 한다면 [ADR 안내와 결정 목록](docs/decisions/README.md)을 먼저 확인하세요.

## Obsidian에서 읽기

이 저장소 폴더를 Obsidian vault로 열 수 있습니다.

```text
Open folder as vault -> /Users/sanghoon/Desktop/shoon/project/mate/mate-docs
```

모든 문서는 Markdown이므로 GitHub, Obsidian과 AI 도구에서 같은 링크 구조로 읽을 수 있습니다.


# LLM Wiki 운영체계

## Agent Quick Route

- LLM Wiki에 무엇을 남길지 판단할 때: `무엇을 기록하는가`와 `Agent 업데이트 규칙`만 읽는다.
- lesson을 rule/eval로 올릴지 판단할 때: `Lesson 승격 체계`만 읽는다.
- 새 도메인/아키텍처 문서를 만들 때: `문서별 책임`과 필요한 하위 디렉터리 설명만 읽는다.
- 현재 작업 상태가 궁금할 때: 이 문서를 읽지 말고 Linear를 확인한다.
- 토큰을 아껴야 할 때: `llms.md` 목차에서 필요한 문서 하나만 고르고, 연결된 문서를 연쇄적으로 전부 읽지 않는다.

## 목적

Mate의 LLM Wiki는 대화 기록 저장소가 아니다.

목적은 Codex, Claude, 사람 개발자가 다음 작업을 시작할 때 같은 결정을 반복해서 다시 묻지 않도록 하는 것이다.

현재 해야 할 일, 담당, 상태, 다음 액션은 Linear에서 관리한다. LLM Wiki는 현재 진행판이 아니라 장기 기억이다.

## 핵심 구조

```mermaid
flowchart TD
    A["llms.md<br/>진입점"] --> B["domain<br/>도메인 지식"]
    A --> C["architecture<br/>시스템 구조와 정책"]
    A --> D["decisions<br/>ADR"]
    A --> E["features<br/>기능 해설"]
    A --> F["lessons<br/>반복 방지 메모"]
    A --> G["study<br/>학습 노트"]
    A --> H["Linear<br/>현재 작업 상태"]

    I["mate-backend agent"] --> A
    J["mate-pipelines agent"] --> A
    I --> H
    J --> H
```

## 문서별 책임

### `llms.md`

LLM과 사람이 처음 읽는 목차다.

긴 설명을 넣지 않고, 어떤 문서를 읽어야 하는지 안내한다.

### `docs/domain`

제품과 업무 도메인 지식이다.

예:

- 공고
- 정정공고
- 참가가능지역
- 업종/면허
- 시공업체 프로필

domain 문서는 개발자만 보는 문서가 아니다. 비개발자, 기획자, 새 동료도 읽고 같은 용어를 사용할 수 있어야 한다.

따라서 용어 정의, 실제 업무 의미, 예시, 화면/추천/데이터 수집에서의 사용 맥락을 함께 적는다.

### `docs/architecture`

시스템 구조와 repo 간 경계다.

예:

- Airflow와 backend 역할
- source payload 저장 정책
- jOOQ 전환 정책
- LLM Wiki 운영 방식

architecture 문서는 기술 선택만 나열하지 않는다. 왜 그런 구조가 필요한지, 어떤 문제를 막는지, 비개발자가 봐도 큰 흐름을 이해할 수 있게 설명한다.

### `docs/decisions`

중요한 결정의 배경, 선택지, 결론을 남긴다.

코드 변경 이력이 아니라 "왜 그렇게 하기로 했는가"를 남긴다.

decision 문서는 나중에 합류한 사람이 "왜 이 방향으로 갔는지"를 다시 회의하지 않아도 될 만큼 배경과 이유가 선명해야 한다.

### `docs/features`

Mate 기능의 목적, 요구사항 해석, 핵심 설계, 구현 흐름, 테스트 전략, 운영 고려를 남긴다.

작업 로그가 아니라 기능 해설서다. 학습과 블로그 정리에도 재사용할 수 있어야 한다.

feature 문서는 구현자뿐 아니라 기획/운영/동료가 기능의 목적과 동작을 이해할 수 있게 쓴다.

전문 용어를 쓸 때는 처음 등장하는 곳에서 풀어 설명하고, 가능하면 사용자의 실제 상황 예시를 함께 둔다.

### `docs/lessons`

반복되면 비용이 큰 문제 해결 기록을 남긴다.

작업 로그가 아니라 다음번 같은 상황을 막기 위한 운영 메모다.

lesson은 기록으로 끝나면 안 된다. 같은 문제가 반복되거나 한 번이라도 치명적인 위험을 만들 수 있다면 workflow checklist, AGENTS/rules, eval/check로 승격한다.

### `docs/study`

기술 개념을 프로젝트 맥락과 연결해 정리한다.

예:

- jOOQ와 JDBC Driver
- Testcontainers 작동 원리
- 구조화 로깅과 MDC
- Airflow Executor와 Worker
- CGLIB proxy와 type erasure

목표는 단순 요약이 아니라 "왜 Mate에서 이 개념을 공부했는가", "밑바닥에서 어떤 컴포넌트가 어떤 순서로 움직이는가", "프로젝트에 어떻게 적용되는가", "면접/블로그에서 어떻게 설명할 수 있는가"까지 남기는 것이다.

study 문서와 lessons 문서는 Notion Troubleshooting Log처럼 상세해야 한다. 가능한 한 블로그에 바로 옮길 수 있는 초안 품질을 기본값으로 한다.

좋은 문서는 제목, 도입, 문제의식, 흐름도, 내부 동작, 코드 레벨 예시, 디버깅 포인트, 최종 원칙, 결론이 자연스럽게 이어진다. 나중에 다시 읽으면 개념을 복원할 수 있어야 하고, 약간만 다듬으면 블로그 글로 발행할 수 있어야 한다.

### Linear

현재 큰 track의 slice 진행 상태를 맞추는 작업 관리 도구다.

구현, 테스트, 리뷰 agent가 같은 slice 상태를 공유할 때는 Linear issue를 기준으로 한다.

기존 `workboard/` 파일은 Linear 도입 전 archive로만 둔다. 앞으로 새 작업 상태는 `workboard`에 만들지 않는다.

## 무엇을 기록하는가

기록한다:

- 함께 고민해서 해결한 문제의 이해 방식
- AI 또는 사람이 제안한 큰 해결 방향과 그 판단 근거
- 나중에 다시 같은 결정을 물어볼 가능성이 높은 설계 이유
- 기능의 목적, 요구사항 해석, 핵심 설계, 테스트 전략
- 프로젝트를 하며 배운 기술 개념과 면접/블로그용 설명
- 비개발자와 새 동료가 도메인/기획/결정을 이해하는 데 필요한 배경 설명과 예시
- 운영 장애나 반복 실수 방지에 필요한 메모
- 여러 repo에 영향을 주는 도메인/아키텍처 합의
- 면접/학습/운영에서 다시 설명해야 할 핵심 개념

기록하지 않는다:

- 구현 과정의 세부 작업 로그
- 파일별 변경 목록
- 테스트 명령 실행 로그
- 단순 실행 로그
- 오늘 어떤 명령을 실행했는지
- 일회성 테스트 실패
- Git diff로 충분히 알 수 있는 변경 목록
- 특정 workflow 안에서만 의미 있는 세부 구현 checklist

## Agent 업데이트 규칙

각 workflow agent는 작업 종료 전에 Wiki Update Check를 수행한다.

질문:

1. 이번 작업에서 장기적으로 남길 결정이 생겼는가?
2. 같은 문제가 다시 발생하면 비용이 클 만큼 중요한 lesson이 있는가?
3. backend와 pipelines 모두 알아야 하는 계약이나 경계가 바뀌었는가?
4. 기능 해설서나 학습 노트로 남기면 이후 개발, 면접, 블로그에 재사용할 내용이 있는가?
5. 비개발자나 새 동료가 이해해야 할 도메인 합의가 생겼는가?

하나라도 `yes`면 `mate-docs`를 업데이트하거나, 현재 workflow가 파일 편집을 금지하는 경우 최종 응답에 업데이트 후보를 명시한다.

현재 작업 상태만 바뀐 경우에는 LLM Wiki를 수정하지 않고 Linear를 업데이트한다.

## Lesson 승격 체계

`docs/lessons`는 과거 기록 저장소가 아니라 미래 agent를 제어하기 위한 후보 규칙 저장소다.

승격 흐름은 다음과 같다.

```mermaid
flowchart LR
    A["실수/교훈 기록"] --> B["반복 가능성 판단"]
    B --> C["Linear issue에서 사전 차단"]
    C --> D["workflow 종료 시 검증"]
    D --> E["반복되면 rule/eval/check로 승격"]
```

lesson 문서는 가능하면 다음 구조를 따른다.

```md
## Problem
무엇이 문제였는가.

## Impact
다시 발생하면 어떤 피해가 생기는가.

## Root Cause
왜 발생했는가.

## Detection
다음번에 agent나 사람이 어떻게 알아차릴 수 있는가.

## Prevention
다음번에 어떤 규칙, 체크, 테스트로 막을 것인가.

## Escalation
- Status: lesson | checklist | rule | eval | automated-check
- Trigger:
  - 같은 실수 2회 반복
  - 보안/데이터 손상 가능
  - cross-repo 계약 위반
  - 배포/운영 장애 가능
- Owner Surface:
  - LLM Wiki
  - AGENTS.md
  - workflow
  - Linear template
  - eval/check
```

승격 기준은 다음과 같다.

| 단계 | 기준 | 예시 |
|---|---|---|
| lesson 유지 | 한 번 발생했고 영향이 작거나 자동 체크가 애매함 | 특정 디버깅 과정에서 배운 점 |
| workflow checklist 승격 | agent가 시작/종료 전에 확인하면 막을 수 있음 | validation 누락, Linear/plan/git mismatch |
| AGENTS/rules 승격 | 모든 작업에서 항상 지켜야 하며 위반 시 구조가 깨짐 | 사용자 변경 되돌리지 않기, 승인 없는 commit 금지 |
| eval/check 승격 | 반복 가능성이 높고 pass/fail 판정 가능함 | forbidden file 수정, 새 dependency 근거 누락 |
| automated-check 승격 | 사람이 매번 확인하면 피곤하고 파일/명령으로 기계 판정 가능함 | Linear key 없는 branch, validation command 누락 |

바로 승격 후보로 본다:

- long transaction 안에서 external IO 수행
- 근거 없는 새 dependency 추가
- issue scope 밖 파일/기능 수정
- backend/pipelines/docs 간 계약 drift

## `llms.md` 인덱스 관리

`llms.md`는 자동 생성 파일이 아니다.

새 domain, architecture, decision, feature, lesson, study 문서를 만들었다면 해당 문서가 다른 사람이 찾아야 할 주요 문서인지 판단하고 `llms.md` 또는 해당 카테고리의 `README.md`에 수동으로 등록한다.

등록 기준:

- 프로젝트의 현재 방향을 이해하는 데 필요한 문서
- 새 agent가 작업 전에 읽어야 하는 문서
- 반복 참조할 가능성이 높은 기능/학습/트러블슈팅 문서
- Linear issue를 이해하는 데 필요한 장기 문서

등록하지 않아도 되는 것:

- 임시 메모
- 아직 정제되지 않은 초안
- 특정 workflow 실행 안에서만 의미 있는 내부 기록

`현재 작업 상태`는 Linear가 관리한다.

- 새 track이 승인되면 design workflow는 Linear issue/project 생성 또는 갱신을 제안한다.
- `llms.md`에는 현재 작업판을 두지 않는다.
- 완료된 track의 진행 상태는 Linear/GitHub/commit history에서 확인한다.
- implement, test, review workflow는 Linear issue, `implementation_plan.md`, git diff, 실제 코드를 기준으로 이어받는다.
- inspect workflow는 Linear 상태, implementation plan, git diff, validation 결과가 서로 충돌하지 않는지 확인한다.

## 독자 수준

문서의 기본 독자는 "미래의 나", "새로 합류한 개발자", "기획/운영 동료"다.

도메인, 기획, architecture, decision, feature 문서는 비개발자도 큰 맥락을 이해할 수 있어야 한다.

작성할 때 다음을 지킨다.

- 용어를 처음 사용할 때 정의한다.
- 실제 업무에서 어떤 의미인지 설명한다.
- 사용자나 운영자 관점의 예시를 든다.
- 기술 선택은 비즈니스/운영 문제와 연결해서 설명한다.
- 결정된 것과 아직 결정되지 않은 것을 구분한다.
- 약어와 내부 코드명을 설명 없이 쓰지 않는다.

## Agent 시작 규칙

각 workflow agent는 workflow-specific planning 전에 아래 순서로 읽는다.

1. 사용자 메시지 또는 현재 대화에서 Linear issue key/title을 확인한다.
2. 브랜치명에 `MAT-123` 같은 key가 있으면 해당 Linear issue를 우선 사용한다.
3. 사용자가 issue를 지정하지 않았고 브랜치에서도 찾지 못하면 Linear에서 후보를 추론한다.
   - 현재 Cycle에서 현재 repo label이 맞고 `Ready`이며 blocker가 없는 child issue를 본다.
   - 후보가 여러 개면 due date, priority, dependency 순서로 좁힌다.
   - test/review/inspect workflow는 Linear issue를 참고하되 실제 `git diff`, 코드, 테스트 상태를 독립적으로 확인한다.
   - 후보가 하나면 사용자에게 확인하고, 후보가 여러 개면 추천 후보와 이유를 제시한다.
4. 그래도 Linear issue가 없으면 현재 작업 상태의 원천이 없다고 보고하고, 필요하면 issue 생성 또는 지정이 필요하다고 말한다.
5. `../mate-docs/llms.md`
6. 현재 repo의 `implementation_plan.md`
7. 실제 `git diff` 또는 `git status`

Linear issue, implementation plan, git diff가 서로 다른 진행 상태를 말하면 먼저 context mismatch로 보고한다.

test workflow는 Linear issue와 실제 구현 diff를 보고 테스트 범위를 스스로 판단한다.

review workflow는 Linear issue, 구현 diff, 테스트 diff, 설정 변경을 보고 리뷰 범위를 잡는다.

inspect workflow는 Linear issue, implementation plan, git diff, validation 결과가 같은 track 상태를 말하는지 확인한 뒤 QC를 시작한다.

Cycle, due date, parent/child issue 구조와 blocking 관계는 design/orchestrator가 관리한다. implement, test, review, inspect workflow는 현재 issue의 상태를 자기 단계에 맞게 전환한다. parent issue는 모든 child와 완료 조건을 확인한 뒤 사용자 승인으로 닫는다.

## Obsidian 사용

Obsidian은 저장소가 아니라 Markdown 편집기이자 그래프 뷰어다.

실제 원본은 Git으로 관리되는 `mate-docs` 폴더다.

문서끼리 연결할 때는 일반 Markdown 링크를 우선 사용한다. Obsidian 전용 `[[wiki link]]`는 편하지만 GitHub에서도 읽기 좋은 링크가 필요할 때는 Markdown 링크를 사용한다.

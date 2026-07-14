# Linear 작업 관리 정책

## Agent Quick Route

- 새 issue/project 구조를 설계할 때: `Linear Issue 기본 단위`, `Parent/Child Issue 원칙`, `Issue 템플릿`만 읽는다.
- 작업 시작 issue를 찾을 때: `Agent 시작 규칙`과 `Workflow Phase 관리`만 읽는다.
- phase/status 전환이 필요할 때: `권장 상태 흐름`, `Workflow Phase 관리`만 읽는다.
- PR 연결 규칙이 필요할 때: `Branch와 PR Linking`만 읽는다.
- 토큰을 아껴야 할 때: 전체 문서를 다시 읽지 말고 이 Quick Route로 필요한 섹션만 연다.

## 목적

Mate의 현재 작업 상태는 Linear에서 관리한다.

LLM Wiki는 "무엇을 알고 있어야 하는가"를 담당하고, Linear는 "지금 무엇을 해야 하는가"를 담당한다. `implementation_plan.md`는 현재 track의 설계/구현 합의, git diff는 실제 변경 사실이다.

## 역할 분리

| 구분 | 담당 도구 | 예시 |
| --- | --- | --- |
| 현재 할 일 | Linear | `업종 필터 조회 API` |
| 작업 상태 | Linear | Todo, In Progress, In Review, Done |
| 담당/우선순위 | Linear | 담당자, 우선순위, 마감 |
| 구현 합의 | `implementation_plan.md` | active_track, scope, non-goals, validation |
| 실제 변경 사실 | Git diff / PR | 변경 파일, 코드, 테스트 |
| 도메인 지식 | LLM Wiki | 참가가능지역의 의미, 업종/면허 용어 |
| 아키텍처 결정 | LLM Wiki ADR | Airflow를 수집 경로로 사용 |
| 반복 방지 lesson | LLM Wiki | long transaction 알림 설계 |
| 학습/블로그 초안 | LLM Wiki | Testcontainers 작동 원리 |

workflow 간 handoff는 Linear, `implementation_plan.md`, git diff, final response, PR description으로 처리한다.

## Linear Issue 기본 단위

Linear issue는 너무 크면 안 된다. 좋은 child issue는 한 repo에서 review 가능한 하나의 논리 slice를 담는다.

예:

- backend: `업종 필터 조회 HTTP API`
- backend: `공고 면허제한 source payload 정규화`
- pipelines: `나라장터 면허제한 API client 추가`
- pipelines: `면허제한 payload를 backend ingest API로 전달`

여러 repo가 필요한 capability는 parent issue로 묶고, repo별 child issue를 둔다.

```text
Parent: feature: 업종 마스터 기반 구축
  - backend: 업종 마스터 스키마/저장/조회
  - pipelines: 나라장터 업종 및 근거법규 API 수집
```

## Status 정책

Linear의 `Status`는 큰 흐름만 표현한다.

```text
Todo        = 아직 실행 전
In Progress = implement/test 진행 중이거나 다음 workflow 대기 중
In Review   = review/inspect/PR 준비 단계
Done        = 완료된 child issue
```

implement, test, review, inspect 같은 세부 단계는 짧은 Linear comment, final response, PR description에 남긴다. Linear 목록에서는 큰 상태와 repo/focus/priority만 보고 다음 액션을 판단할 수 있게 유지한다.

예:

```text
Implemented backend list/detail query API.
Validation: ./gradlew test passed.
Next recommended workflow: review.
```

## current-focus

`current-focus` 라벨은 현재 집중할 capability와 바로 실행할 child issue에만 붙인다.

원칙:

- parent issue 하나와 즉시 실행할 child issue에만 붙인다.
- 이전 focus가 끝났거나 다음 focus로 이동하면 제거를 제안한다.
- implement/test/review/inspect agent는 사용자 요청 없이 focus를 옮기지 않는다.
- focus 관리는 design/orchestrator가 담당한다.

## PR Linking

PR 본문은 Linear 자동 연결을 위해 다음 원칙을 따른다.

```text
Fixes MAT-123  # 이번 PR이 완료시키는 child issue
Refs MAT-14    # 관련 parent issue
```

parent issue는 child가 모두 끝났더라도 자동으로 닫지 않는다. Done Criteria와 통합 상태를 확인한 뒤 사용자 승인으로 처리한다.

## Workflow별 Linear 사용 원칙

### design workflow

- Parent/child issue 구조를 제안한다.
- 목표, 범위, 비목표, 예상 slice를 정리한다.
- 현재 집중할 작업이 정해지면 `current-focus` 라벨을 parent issue와 바로 실행할 child issue에만 붙인다.
- repo가 둘 이상 필요한 기능은 parent 아래에 repo별 child issue로 나누고 blocking 관계를 명시한다.
- 장기 결정은 LLM Wiki의 decision/domain/architecture 문서로 승격한다.
- 코드 구현이나 테스트 작성까지 확장하지 않는다.

### implement workflow

- Linear child issue 하나를 기준으로 작업한다.
- 시작 전 issue가 blocked가 아니고 구현 대상인지 확인한다.
- 시작 시 issue를 `In Progress`로 맞춘다.
- `implementation_plan.md`, Linear issue, branch, git status가 같은 track을 가리키는지 확인한다.
- 구현 전략과 slice를 먼저 보고하고 사용자 승인을 받는다.
- slice마다 사용자가 직접 코드를 작성할지, agent가 적용할지 묻는다.
- 코드 수정과 slice-scoped validation만 수행한다.
- 완료 시 final response에 변경 파일, 동작 변경, 검증 결과, 다음 권장 workflow를 짧게 남긴다.
- 필요한 경우 Linear에는 "구현 완료, 테스트 대기" 수준의 짧은 comment만 남긴다.

### test workflow

- Linear issue와 실제 git diff를 보고 테스트 범위를 독립적으로 판단한다.
- 시작 시 issue를 `In Progress`로 유지한다.
- 구현 agent의 설명을 정답으로 사용하지 않는다.
- 승인된 도메인 규칙, ADR, API 계약, 인수 조건을 기대 결과의 기준으로 삼고 production code와 기존 테스트는 검증 대상으로 분석한다.
- 완료 시 final response에 추가/변경된 테스트, 검증 결과, 남은 공백, 다음 권장 workflow를 짧게 남긴다.
- 필요한 경우 Linear에는 "테스트 완료, 리뷰 대기" 또는 "테스트 blocked" 정도만 남긴다.

### review workflow

- Linear issue, 실제 코드 diff, 테스트 diff, 설정 변경을 보고 리뷰 범위를 정한다.
- 시작 시 issue를 `In Progress` 또는 `In Review`로 둔다.
- findings는 실제 코드와 테스트 기준으로 판단한다.
- 반복될 가능성이 높은 문제만 LLM Wiki lesson으로 승격한다.
- 수정이 필요하면 사용자 승인 후 review-driven fix를 적용한다.
- 미해결 P0/P1이 없으면 issue를 `In Review`로 둔다.

### inspect workflow

- Linear issue 상태, `implementation_plan.md`, git diff, 테스트 상태를 최종 정합성 확인한다.
- 시작 전 issue가 `In Review` 또는 사용자가 명시한 QC 대상인지 확인한다.
- 최종 QC를 실행한다.
- conventional commit 메시지를 제안한다.
- 사용자 승인 후 commit, push, PR 생성을 수행한다.
- PR이 생성되면 Linear issue에 PR 링크와 QC 결과를 짧게 남긴다.
- PR이 준비되면 issue는 `In Review`로 유지한다.
- PR merge 이후에만 Done 전환을 제안한다.

## Agent 시작 규칙

각 workflow agent는 시작할 때 다음 순서로 확인한다.

1. 사용자 메시지, 현재 대화, 현재 브랜치명에서 Linear issue key/title을 확인한다.
2. 브랜치명에 `MAT-123` 같은 issue key가 있으면 해당 Linear issue를 현재 작업으로 사용한다.
3. 사용자와 브랜치에서 issue를 찾지 못하면 Linear에서 후보를 추론한다.
   - implement workflow는 `current-focus` + 현재 repo label + blocked 아님 이슈를 우선 찾는다.
   - test/review/inspect workflow는 `current-focus`, 현재 repo label, 실제 `git diff`, `active_track`을 함께 보고 대상 후보를 찾는다.
   - 후보가 하나면 그 이슈를 진행 후보로 보고하고 사용자 확인을 받는다.
   - 후보가 여러 개면 우선순위, blocking 관계, parent/child 순서, 변경 파일과의 연결 근거를 보여주고 선택을 요청한다.
4. 위 방법으로도 Linear issue를 찾지 못하면 "현재 작업 상태의 원천이 없다"고 보고하고, issue 생성 또는 지정을 제안한다.
5. `../mate-docs/llms.md`에서 해당 작업에 필요한 도메인/아키텍처 문서를 찾는다.
6. 현재 repo의 `implementation_plan.md`가 Linear issue와 같은 작업을 가리키는지 확인한다.
7. 실제 `git status`, `git diff`, PR 상태와 Linear 상태가 충돌하면 먼저 context mismatch로 보고한다.

Context budget:

- Linear는 상태판으로 사용한다. full issue fetch는 새 track 시작이나 정보 부족 시에만 한다.
- `implementation_plan.md`가 현재 Linear issue와 같은 `active_track`을 가리키면 Linear description을 다시 읽지 않는다.
- 세부 기준은 [Context Budget Policy](context-budget-policy.md)를 따른다.

## Agent 종료 규칙

작업 종료 시 agent는 다음을 정리한다.

- Linear에서 상태를 바꿔야 하는지
- Linear issue에 남길 짧은 결과 요약이 있는지
- LLM Wiki에 승격할 장기 지식이 생겼는지
- 실행한 validation과 남은 risk가 무엇인지

Linear에 남길 내용은 짧아야 한다.

예:

```text
Implemented backend list/detail query API.
Validation: ./gradlew test passed.
Next: review.
```

남기지 않는 것:

- 긴 구현 로그
- 전체 테스트 로그
- 단순 파일 목록 반복
- agent 사고 과정

## LLM Wiki와의 경계

Linear에는 현재 상태와 다음 행동만 남긴다.

LLM Wiki에 남기는 것은 다음뿐이다.

- 나중에 같은 판단을 반복하지 않기 위한 도메인 지식
- 아키텍처 결정과 이유
- 반복될 가능성이 높은 장애/실수/운영 lesson
- 학습 또는 블로그 수준으로 정리할 가치가 있는 긴 설명

단순 진행 기록, 매 slice 완료 로그, 테스트 실행 로그는 Wiki에 남기지 않는다.

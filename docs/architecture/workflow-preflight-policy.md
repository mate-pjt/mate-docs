# Workflow Preflight Policy

이 문서는 backend, pipelines agent가 작업 시작 전에 같은 방식으로 "무슨 작업을 하고 있는지" 판단하기 위한 공통 기준이다.

핵심은 하나다.

```text
현재 track을 먼저 식별하고, 가장 작은 근거부터 읽는다.
```

토큰 비용을 줄이기 위해 이 문서는 [Context Budget Policy](context-budget-policy.md)를 따른다. agent는 현재 판단에 필요한 가장 작은 source부터 읽고, metadata/status/diff stat으로 부족할 때만 전체 문서나 상세 diff를 연다.

## 목적

workflow 파일마다 Linear, implementation plan, git diff 확인 규칙을 길게 반복하지 않기 위해 공통 판단 기준을 이 문서에 둔다. 각 workflow는 자기 역할에 필요한 추가 규칙만 가진다.

## Source Of Truth

작업 상태의 원천은 다음 순서로 판단한다.

1. 사용자가 명시한 Linear issue key
2. 현재 브랜치명에 포함된 issue key
3. `implementation_plan.md` 상단 metadata
4. 현재 Cycle에서 repo label이 맞고 `Ready`이며 blocker가 없는 child issue
5. 같은 조건의 후보가 여러 개면 due date, priority, dependency 순서

Linear issue를 끝내 식별할 수 없으면 구현, 테스트, 리뷰, inspect를 시작하지 않는다. 이때는 issue 생성 또는 지정이 필요하다고 보고한다.

## 읽기 순서

agent는 시작할 때 다음 순서로 확인한다.

1. 사용자 요청에 Linear issue key가 있는지 확인한다.
2. 현재 branch 이름에서 `MAT-xx` key를 확인한다.
3. `implementation_plan.md` 상단 metadata를 확인한다.
4. `git status --short`, `git diff --stat`, `git diff --name-only`로 실제 변경 범위를 확인한다.
5. 위 정보가 충돌하거나 부족할 때만 Linear description, full diff, LLM Wiki 긴 문서를 연다.

## Implementation Plan Metadata

새 계획서는 다음 세 값을 정확히 사용한다.

```yaml
status: draft | approved
readiness: ready | blocked
active_track: MAT-xx-short-name
```

- implement workflow는 `status: approved`와 `readiness: ready`가 모두 맞을 때만 시작한다.
- `status: approved`여도 선행 작업이 남아 `readiness: blocked`라면 구현하지 않는다.
- 기존 계획서의 `phase: approved`, `phase: blocked-*`는 전환 기간에만 launcher가 호환한다. 새 계획서의 준비 상태에는 `phase`를 사용하지 않는다.
- workflow 승인 기록은 현재 `active_track`, workflow 종류, 승인 label이 모두 일치할 때만 유효하다.

## Track Mismatch 처리

`implementation_plan.md`, Linear issue, branch, git diff가 서로 다른 작업을 가리키면 세부 파일을 더 열기 전에 context mismatch로 보고한다.

우선 다음을 판단한다.

- 현재 git diff가 어떤 track에 속하는지
- 현재 Linear issue와 branch가 어떤 issue를 가리키는지
- 현재 `implementation_plan.md`가 최신 설계인지
- 이전 작업의 uncommitted 변경이 현재 작업과 섞였는지

과거 작업 기록은 현재 판단 근거가 아니다. 필요한 경우 mismatch를 보고하고, 현재 Linear issue, implementation plan, git diff를 기준으로 진행한다.

## Linear 사용 기준

Linear는 현재 상태판이다.

- Cycle은 blocker가 없고 이번 기간에 바로 실행할 issue를 묶는다.
- Status는 `Backlog -> Ready -> In Progress -> In Review -> Ready to Merge -> Done`의 현재 위치를 표현한다.
- blocker가 남은 issue는 Cycle 밖의 `Backlog`에 두고, blocker가 모두 끝나면 현재 Cycle과 `Ready`로 이동한다.
- Linear comment는 예외적 실패나 중요한 인계가 있을 때만 짧게 남긴다.

## PR Linking

PR을 만들 때 완료되는 child issue만 `Fixes MAT-xx`로 연결한다. parent issue, project-level issue, epic 성격의 issue는 `Refs MAT-yy`로만 연결한다.

## Context Budget 기준

- `llms.md`는 목차로만 사용한다.
- 큰 문서는 필요한 섹션만 연다.
- `git diff` 전체보다 `git diff --stat`, `git diff --name-only`, path-scoped diff를 먼저 사용한다.
- Linear issue full fetch는 새 track 시작 또는 정보 부족 시에만 한다.
- launcher 계약 변경 후에는 각 저장소의 `.agents/bin/workflow-self-test`를 실행한다.

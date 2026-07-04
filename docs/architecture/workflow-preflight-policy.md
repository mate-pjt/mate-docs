# Workflow Preflight Policy

## 목적

workflow agent가 시작할 때 긴 Linear 본문, 큰 LLM Wiki 문서, 전체 git diff를 습관적으로 읽지 않게 하는 공통 preflight 정책이다.

핵심은 하나다.

```text
현재 track을 먼저 식별하고, 가장 작은 근거부터 읽는다.
```

## 읽기 순서

agent는 시작할 때 다음 순서로 확인한다.

1. 사용자 요청에 Linear issue key가 있는지 확인한다.
2. 현재 branch 이름에서 `MAT-xx` key를 확인한다.
3. `implementation_plan.md` 상단 metadata를 확인한다.
4. `git status --short`, `git diff --stat`, `git diff --name-only`로 실제 변경 범위를 확인한다.
5. 위 정보가 충돌하거나 부족할 때만 Linear description, full diff, LLM Wiki 긴 문서를 연다.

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

- status는 큰 흐름만 표현한다.
- `phase:*` label은 사용하지 않는다.
- `current-focus`는 현재 capability와 바로 실행할 child issue에만 붙인다.
- 세부 workflow 단계는 짧은 Linear comment, final response, PR description으로 표현한다.

## Context Budget 기준

- `llms.md`는 목차로만 사용한다.
- 큰 문서는 필요한 섹션만 연다.
- `git diff` 전체보다 `git diff --stat`, `git diff --name-only`, path-scoped diff를 먼저 사용한다.
- Linear issue full fetch는 새 track 시작 또는 정보 부족 시에만 한다.

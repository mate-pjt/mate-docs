# Workflow Preflight Policy

Backend, pipelines, admin workflow가 같은 PR slice를 이어받기 위한 공통 시작 계약이다.

## Source of truth

아래 순서로 현재 child issue를 식별한다.

1. 사용자가 지정한 `MAT-xx`
2. 현재 branch의 `MAT-xx`
3. issue-specific implementation plan의 `linear_issue`와 `active_track`
4. 현재 Cycle의 repo label, `Ready`, dependency 조건에 맞는 child issue

후보가 여러 개면 due date, priority, dependency 순서로 추천한다. 선택 결과는 사용자에게 한 줄로 보고한다.

## Start evidence

```text
Linear child issue
→ implementation plan metadata
→ git status --short
→ git diff --stat
→ git diff --name-only
→ 필요한 path-scoped diff
```

Linear issue, plan, branch, diff가 같은 PR slice를 가리키는지 확인한다. 차이가 있으면 현재 diff가 속한 issue와 보존할 사용자 변경을 먼저 식별한다.

## Required Linear contract

새 child issue는 다음 필드를 제공한다.

- `done_when`
- `non_goals`
- `allowed_files`
- `risk_checks`
- `validation_commands`

Workflow는 이 필드를 scope와 finish gate의 기준으로 사용한다.

## Implementation plan metadata

```yaml
status: draft | approved
readiness: ready | blocked
active_track: MAT-123-short-name
linear_issue: MAT-123
repository: mate-backend
parent_issue: MAT-100
```

Implement는 `status: approved`, `readiness: ready` 계획을 사용한다. 작업 worktree의 plan은 해당 child issue 하나를 설명한다.

## Workflow handoff

- design은 child issue와 issue-specific plan을 승인 상태로 만든다.
- implement, test, review, inspect는 같은 child issue와 diff를 이어받아 `In Progress`를 유지한다.
- inspect는 full local QC와 PR 내용을 준비한다.
- PR 생성은 `In Review`, clean CI와 사용자 final check 완료는 `Ready to Merge`, merge 확인은 `Done`에 대응한다.

## Context budget

- `llms.md`는 필요한 장기 문서를 고르는 색인으로 사용한다.
- metadata, status, diff stat, path-scoped diff 순서로 맥락을 펼친다.
- Linear full description은 새 track 시작과 정보 보강에 사용한다.
- launcher 계약 변경은 저장소의 workflow self-test로 검증한다.

## 지시 작성 기준

- 실행 지시는 원하는 행동과 완료 증거를 직접 쓴다. 예: `현재 PR slice의 focused test를 실행한다.`
- 별도 지시가 없어도 선택하지 않을 행동은 규칙에 추가하지 않는다.
- 실제 사고를 막는 경계는 금지형으로 명시한다. 승인된 workspace·repository·worktree 밖 접근, 사용자 변경 훼손, 비밀값·민감 payload 노출, 승인 전 commit·push·PR, 파괴적 데이터 변경이 여기에 해당한다.
- 금지 경계에는 보호 대상과 승인 주체를 함께 적어 agent가 적용 범위를 판단할 수 있게 한다.

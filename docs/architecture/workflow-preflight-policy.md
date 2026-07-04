# Workflow Preflight Policy

이 문서는 backend, pipelines agent가 작업 시작 전에 같은 방식으로 "무슨 작업을 하고 있는지" 판단하기 위한 공통 기준이다.

토큰 비용을 줄이기 위해 이 문서는 [Context Budget Policy](context-budget-policy.md)를 따른다. agent는 현재 판단에 필요한 가장 작은 source부터 읽고, summary/metadata/status/diff stat으로 부족할 때만 전체 문서나 상세 diff를 연다.

## 목적

workflow 파일마다 Linear, task 문서, git diff 확인 규칙을 길게 반복하지 않기 위해 공통 판단 기준을 이 문서에 둔다. 각 workflow는 자기 역할에 필요한 추가 규칙만 가진다.

## Source Of Truth

작업 상태의 원천은 다음 순서로 판단한다.

1. 사용자가 명시한 Linear issue key
2. 현재 브랜치명에 포함된 issue key
3. `current-focus` 라벨과 repo label이 함께 붙은 unblocked child issue
4. active project 안에서 repo label, blocking 관계, 최근 대화 맥락이 맞는 child issue

Linear issue를 끝내 식별할 수 없으면 구현, 테스트, 리뷰, inspect를 시작하지 않는다. 이때는 issue 생성 또는 지정이 필요하다고 보고한다.

## Optional Context Pack

Context Pack은 필수가 아니다. Linear current-focus, `implementation_plan.md` metadata, `Handoff Summary`, `git diff --stat/name-only`로 충분하면 만들거나 읽지 않는다.

- 이미 있으면 이 파일을 읽고, 부족할 때만 Linear description, LLM Wiki, task detail을 연다.
- 없으면 blocker도 아니고 누락도 아니다.
- cross-repo, 장기 작업, Linear 접근 불안정, 반복 맥락 조회가 있는 경우에만 20~40줄 안의 Context Pack 생성을 제안한다.
- Context Pack은 source of truth가 아니라 라우터다. 실제 판단은 Linear, implementation plan, task summary, git diff로 검증한다.

## Track Matching

`implementation_plan.md`의 `active_track`과 workflow별 `tasks/*.md`의 `track`은 같은 큰 작업 범위를 가리켜야 한다.

- track이 같으면 같은 작업 범위이므로 완료된 slice도 보존한다.
- track이 다르고 이전 track이 완료됐다면 해당 workflow의 task 파일만 새 작업표로 교체한다.
- 이전 track이 미완료이거나 uncommitted 변경이 있으면 task 파일을 지우지 말고 blocker로 보고한다.
- 다른 workflow의 task 파일은 직접 초기화하지 않는다.

## Handoff Summary First

downstream workflow는 upstream task 문서 전체를 먼저 읽지 않는다.

먼저 확인할 것:

- 해당 task 파일의 track metadata
- 최상단 `Handoff Summary`
- `git diff --name-only`
- 필수 validation 결과

detail 섹션은 다음 경우에만 연다.

- `Handoff Summary`가 없다.
- summary가 실제 diff와 충돌한다.
- 테스트/리뷰/inspect 범위를 정하기에 정보가 부족하다.

## Linear Phase

각 workflow는 작업 시작과 종료 시 Linear phase를 짧게 맞춘다.

- implement 시작: `In Progress + phase:implement`
- implement 완료: `In Progress + phase:test`
- test 시작/완료: `In Progress + phase:test` -> `In Progress + phase:review`
- review 시작/완료: `In Progress + phase:review` -> `In Review + phase:inspect`
- inspect 시작/완료: `In Review + phase:inspect` -> `In Review + phase:pr`

Linear 도구를 사용할 수 없으면 최종 응답에 필요한 상태 업데이트를 명시한다.

## PR Linking

PR을 만들 때 완료되는 child issue만 `Fixes MAT-xx`로 연결한다. parent issue, project-level issue, epic 성격의 issue는 `Refs MAT-yy`로만 연결한다.

## Context Mismatch

다음 중 하나라도 서로 다른 작업을 가리키면 코드를 수정하지 말고 context mismatch로 보고한다.

- Linear issue
- `implementation_plan.md`
- 현재 workflow의 task 파일
- upstream `Handoff Summary`
- 현재 브랜치명
- 실제 git diff

## Budget

workflow는 필요한 문서만 읽는다. 특히 downstream 단계는 전체 task 문서 대신 summary를 먼저 읽고, 불충분할 때만 세부 내용을 연다.

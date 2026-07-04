# Context Budget Policy

Mate는 Linear, LLM Wiki, workflow task 파일, git diff를 함께 사용한다. 이 구조는 강하지만, 아무 기준 없이 모두 읽으면 한 작업을 시작할 때마다 토큰을 크게 소모한다.

이 문서는 agent가 필요한 맥락은 놓치지 않으면서도, 반복 조회와 과도한 문서 로딩을 줄이기 위한 운영 기준이다.

> Read the smallest source that can answer the current decision. Prefer summaries, metadata, status, diff stat, and targeted sections before opening full documents.

## 기본 원칙

```text
Linear = 현재 상태판
implementation_plan.md = 현재 track의 구현 명세
tasks/*.md = workflow별 scratch/checklist
tasks/context/MAT-xx.md = 선택적 issue 맥락 캐시
LLM Wiki = 장기 도메인/아키텍처 기억
git diff = 실제 변경 사실
```

agent는 이 source들을 같은 목적으로 반복해서 읽지 않는다.

예를 들어 `implementation_plan.md`가 이미 현재 Linear issue와 같은 `active_track`을 가리키면, Linear issue의 긴 description을 다시 읽지 않는다.

## Evidence Ladder

agent는 기본적으로 아래 순서로만 맥락을 펼친다.

```text
사용자 요청
-> 현재 branch / Linear key
-> Linear current-focus/status/labels
-> implementation_plan.md metadata
-> tasks/*.md Handoff Summary
-> git diff --stat
-> git diff --name-only
-> targeted diff
-> full file
-> full document
```

위 단계에서 현재 판단을 할 수 있으면 다음 단계로 넘어가지 않는다.

이미 Context Pack이 있거나 cross-repo/장기 작업처럼 반복 조회 비용이 큰 경우에만 `tasks/context/MAT-xx.md`를 중간에 읽는다.

## Issue Context Pack

issue별 최소 작업 지도는 필요할 때만 `tasks/context/MAT-xx.md`에 둔다.

Context Pack에는 goal, repo, branch, active track, key docs, changed files, must-not-touch, validation, next reader만 짧게 적는다.

원칙:

- 20~40줄 안에서 유지한다.
- 작업 로그를 누적하지 않는다.
- Linear issue description, wiki 문서, implementation plan을 복사하지 않는다.
- Context Pack이 없다면 만들지 말고 먼저 current-focus, plan metadata, Handoff Summary, diff stat으로 충분한지 판단한다.

상세 기준은 [Issue Context Pack](issue-context-pack.md)을 따른다.

## Linear 사용 기준

Linear는 작업 상태를 확인하고 phase/status를 바꾸는 도구다.

해야 하는 것:

- issue id, status, labels, parent/child, blocked 여부 확인
- 새 track 시작 시 issue description 1회 확인
- 완료/전환 시 status와 phase label 업데이트
- 필요한 경우 짧은 상태 comment 작성

피해야 하는 것:

- 같은 issue description을 매 단계마다 full fetch
- parent issue를 매번 full fetch
- current-focus 전체 목록을 습관적으로 반복 조회
- Linear 본문을 구현 명세의 원천으로 계속 사용

권장 흐름:

```text
사용자가 MAT-22를 지정함
-> Linear full fetch 생략 가능
-> implementation_plan.md active_track 확인
-> 필요한 경우 status/label만 업데이트
```

사용자가 issue를 지정하지 않았고 브랜치에서도 찾지 못한 경우에만 `current-focus + repo label`로 후보를 좁힌다.

## 파일 읽기 기준

큰 파일은 전체를 읽기 전에 위치를 찾는다.

권장:

```bash
rg -n "active_track|MAT-22|bulk-upsert" implementation_plan.md
sed -n '1,80p' implementation_plan.md
git diff --stat
git diff -- path/to/file
```

피해야 함:

```bash
cat implementation_plan.md
git diff
rg "industry" .
```

단, 새 domain/design track처럼 큰 그림을 처음 잡는 경우에는 관련 문서를 넓게 읽어도 된다. 이때는 어떤 문서를 왜 읽는지 먼저 말한다.

## Workflow task handoff 기준

`tasks/implement.md`, `tasks/test.md`, `tasks/review.md`는 다음 workflow가 매번 전체를 읽는 로그 파일이 아니다.

각 task 문서는 최상단에 짧은 `Handoff Summary`를 유지한다.

권장 형식:

```md
## Handoff Summary

- Track:
- Phase:
- Changed files:
- Behavior changed:
- Validation:
- Known gaps/risks:
- Next phase:
```

workflow별 추가 항목:

```text
implement: Implemented slices, Acceptance criteria result
test: Test scope, Tests added/changed, Failures/blocked, Remaining gaps
review: Review scope, Findings summary, Fixes applied, Remaining risks
```

Downstream workflow는 먼저 이전 task 문서의 `track` metadata와 `Handoff Summary`만 읽는다.

전체 detail 섹션을 읽는 경우는 다음으로 제한한다.

- summary가 없다.
- summary의 changed files가 실제 `git diff --name-only`와 충돌한다.
- summary의 validation 또는 remaining gaps가 불충분하다.
- review/inspect에서 특정 finding이나 실패 테스트의 근거가 필요하다.
- context mismatch를 진단해야 한다.

이렇게 하면 task 문서는 workflow 간 연결을 유지하면서도, 긴 실행 로그처럼 토큰을 계속 소모하지 않는다.

## 로그와 테스트 출력

테스트나 서버 로그는 전체 출력이 매우 크다.

권장:

- 실패 시 마지막 80~150줄 먼저 확인
- `ERROR`, `Exception`, `Caused by`, `FAILED` 같은 패턴 검색
- Gradle/JUnit 결과는 실패 test 이름과 첫 stacktrace 중심으로 요약

피해야 함:

- Spring condition report 전체 붙여넣기
- 긴 Gradle 로그 전체 재출력
- 같은 실패 로그를 여러 번 다시 읽기

## LLM Wiki 사용 기준

LLM Wiki는 장기 기억이다. 현재 작업 진행 상태를 찾기 위해 매번 여러 문서를 읽지 않는다.

읽어야 하는 경우:

- 도메인 의미가 불확실함
- 같은 결정이 반복될 가능성이 있음
- cross-repo 계약이 관련됨
- 설계/리뷰에서 장기 규칙 확인이 필요함

읽지 않아도 되는 경우:

- 단순 status 변경
- 이미 `implementation_plan.md`에 해당 track의 결정이 정리됨
- 완료된 작업의 세부 진행 기록 확인

## Agent별 적용

### design

넓게 읽을 수 있지만, 최종적으로 `implementation_plan.md`에 현재 track에 필요한 내용만 압축한다.

Linear issue를 만들거나 갱신할 때도 긴 대화 기록을 복사하지 않고 Goal, Scope, Non-goals, References만 남긴다.

### implement

`implementation_plan.md`를 주 원천으로 삼는다.

작업 전에는 전체 repo를 훑지 말고, 관련 패키지와 기존 패턴만 좁혀 읽는다.

### test

Linear 본문보다 실제 구현 diff, task state, test 대상 파일을 우선 본다.

### review

Linear focus는 범위 확인용이다. 실제 리뷰 범위는 git diff와 변경 파일이 결정한다.

### inspect

full context를 다시 읽지 않는다. QC는 `git status`, `diff --stat`, 필요한 validation command, Linear status/label 정합성 중심으로 본다.

## 예외

다음 경우에는 토큰 절약보다 정확도가 우선이다.

- 데이터 손상 가능성이 있는 migration, delete, restore
- 보안/인증/권한 변경
- cross-repo API 계약 변경
- 운영 장애나 재처리 정책
- 사용자가 "아주 자세히", "전체적으로", "처음부터 설명"을 요청한 학습 상황

이 경우에도 읽은 자료와 이유를 짧게 말하고 진행한다.

# Linear 작업 관리 정책

## Agent Quick Route

- 새 작업 구조를 만들 때: `작업 계층`, `Cycle과 마감`, `Workflow 상태 전환`의 Design 항목을 읽는다.
- 다음 작업을 찾을 때: `Status 정책`, `작업 선택 순서`를 읽는다.
- 단계가 바뀔 때: `Workflow 상태 전환`을 읽는다.
- PR을 만들 때: `Branch와 PR 연결`을 읽는다.

## 목적

Linear는 Mate의 현재 작업과 다음 행동을 공유하는 상태판이다.

```text
Linear                 = 지금 무엇을 언제 어떤 순서로 하는가
implementation_plan.md = 현재 issue에서 합의한 구현 내용
Git diff / PR           = 실제로 무엇이 바뀌었는가
LLM Wiki               = 나중에도 다시 사용할 도메인·아키텍처 지식
```

같은 내용을 여러 곳에 반복해서 기록하지 않는다.

## 작업 계층

Mate는 다음 세 단계로 관리한다.

```text
Project
  -> 큰 제품 목표

Parent issue
  -> 여러 저장소나 여러 실행 작업이 함께 완성하는 기능

Child issue
  -> 한 저장소에서 구현·테스트·리뷰·PR까지 끝낼 수 있는 작업
```

예:

```text
Project: Mate MVP - 공고 추천 1차
  Parent: 기초금액 수집 및 정규화
    Child: backend 원문 접수·비동기 처리·조회 모델
    Child: pipelines 나라장터 기초금액 window 수집
```

실행 workflow가 직접 집는 단위는 child issue다. 큰 parent issue는 child 진행 상황을 묶어 보는 용도이며, 모든 child와 완료 조건을 확인한 뒤 사용자 승인으로 닫는다.

## Cycle과 마감

Cycle은 "이번 기간에 실제로 집어 실행할 수 있는 작업"을 묶는다.

- 현재 Cycle에는 blocker가 없고 실제로 수행할 child issue를 넣는다.
- blocker가 있는 child는 Cycle 밖의 `Backlog`에 둔다. 마감 약속은 due date와 dependency로 보존한다.
- 큰 parent는 child와 진행률이 중복되므로 일반적으로 Cycle에서 제외한다.
- due date는 실제 마감이 있을 때만 사용한다.
- milestone은 도메인/제품 단계별 묶음에 사용하고, 작업 순서를 대신하지 않는다.

Linear는 Backlog issue를 Cycle에 넣으면 Ready로 전환한다. 따라서 blocker가 모두 끝난 시점에 issue를 현재 Cycle과 `Ready`로 함께 이동한다.

## Status 정책

```text
Backlog        = 미래 작업이거나 blocker가 남아 있음
Ready          = blocker가 없고 바로 시작 가능
In Progress    = implement 또는 test 진행 중
In Review      = review 또는 inspect 진행 중
Ready to Merge = QC 통과 후 PR이 생성되어 merge를 기다림
Done           = merge 완료를 확인함
```

핵심 규칙:

- blocker가 하나라도 남아 있으면 Cycle 밖의 `Backlog`다.
- blocker가 모두 끝나면 design/orchestrator가 현재 Cycle에 넣고 `Ready`로 올린다.
- workflow 단계가 바뀔 때 해당 workflow가 Status를 갱신한다.
- `Done`은 코드 작성 완료가 아니라 merge 완료를 뜻한다.

## Dependency

작업 순서는 제목 번호나 목록 위치가 아니라 `blocked by / blocks` 관계로 표현한다.

예:

```text
MAT-38 공고 목록 공통 Job 전환 ─┐
                                ├─> MAT-36 readiness API
MAT-39 면허제한 공통 Job 전환 ──┘

MAT-36 readiness API -> MAT-11 참가가능지역 수집
MAT-36 readiness API -> MAT-41 기초금액 backend
MAT-41 기초금액 backend -> MAT-42 기초금액 pipelines
```

선행 issue가 `Done`이 되면 그 issue가 막고 있던 후속 작업을 확인하고, 남은 blocker가 없을 때만 `Ready`로 바꾼다.

## Repo와 작업 종류

repo label은 구현 위치를 나타낸다.

- `repo:mate-backend`
- `repo:mate-pipelines`
- `repo:mate-frontend`
- `repo:mate-docs`

`Feature`, `Improvement`, `Bug`는 작업 성격을 나타낸다. 작업 순서와 workflow 단계는 label로 표현하지 않는다.

## 작업 선택 순서

agent는 가장 작은 근거부터 다음 순서로 현재 issue를 찾는다.

1. 사용자가 명시한 `MAT-xx`
2. 현재 브랜치명의 `MAT-xx`
3. `implementation_plan.md`의 `active_track`
4. 현재 Cycle에서 현재 repo label이 붙고 `Ready`이며 blocker가 없는 child issue

4번 후보가 여러 개면 다음 순서로 추천한다.

1. due date가 빠른 작업
2. priority가 높은 작업
3. 더 많은 후속 작업을 막고 있는 선행 작업

test, review, inspect는 새 작업을 고르기보다 현재 branch, 계획서, 실제 diff에서 이어받을 issue를 식별한다.

## Workflow 상태 전환

### Design

- Project와 parent/child 경계를 정한다.
- repo별 child issue와 dependency를 만든다.
- blocker가 없고 이번 기간에 수행할 child를 현재 Cycle에 넣는다.
- 실제 마감이 있으면 due date를 기록한다.
- blocker가 남은 child는 Cycle 밖의 `Backlog`, 바로 시작 가능한 child는 현재 Cycle의 `Ready`로 둔다.
- 장기 결정은 LLM Wiki의 domain/architecture/decision 문서로 남긴다.

### Implement

- `Ready`이고 blocker가 없는 child issue 하나를 선택한다.
- 시작 시 `In Progress`로 바꾼다.
- 승인된 계획에 따라 작은 논리 단위로 구현한다.
- 구현 완료 후에도 test가 남아 있으므로 `In Progress`를 유지한다.

### Test

- 현재 branch, 계획서, 실제 코드 diff로 범위를 독립적으로 판단한다.
- issue를 `In Progress`로 유지한다.
- 승인된 도메인 규칙, ADR, API 계약과 인수 조건을 기대 결과로 사용한다.
- 테스트 완료 후 review가 시작될 때까지 `In Progress`를 유지한다.

### Review

- 시작 시 `In Review`로 바꾼다.
- 코드, 테스트, migration, 설정과 계약을 독립적으로 검토한다.
- 수정 후에도 review/inspect 구간이므로 `In Review`를 유지한다.

### Inspect

- 시작 시 `In Review`로 맞춘다.
- 필수 검증, 리뷰 finding, 변경 범위와 PR 연결을 최종 확인한다.
- QC 통과 후 PR이 생성되면 `Ready to Merge`로 바꾼다.
- 사용자가 merge 완료를 확인하면 `Done`으로 바꾼다.
- 완료된 선행 issue가 막고 있던 후속 issue도 함께 확인한다.

## Branch와 PR 연결

브랜치명에는 child issue key를 포함한다.

```text
feat/MAT-41-base-amount-processing
```

PR 본문은 실제로 완료되는 child만 닫는다.

```text
Fixes MAT-41
Refs MAT-40
```

- `Fixes`: 이 PR merge로 완료되는 child issue
- `Refs`: 관련 parent 또는 함께 참고할 issue

## Linear 코멘트

정상적인 단계 이동은 Status만으로 충분하다. 코멘트는 다음 상황에만 짧게 남긴다.

- 외부 환경이나 계약 문제로 workflow가 막힘
- 다음 담당자가 반드시 알아야 할 중요한 위험이 있음
- PR/QC 결과를 이슈에서 바로 확인할 필요가 있음

긴 구현 로그, 전체 테스트 로그, 파일 목록, agent 사고 과정은 남기지 않는다.

## Context Budget

- 같은 issue description은 새 track 시작 또는 정보 부족 시에만 전체 조회한다.
- 현재 track이 확인되면 `status`, `Cycle`, repo label, blocker만 확인한다.
- `implementation_plan.md`는 metadata와 필요한 섹션부터 읽는다.
- 전체 diff보다 `git diff --stat`, `git diff --name-only`, 경로별 diff를 먼저 본다.
- LLM Wiki는 `llms.md`에서 필요한 문서 하나를 골라 읽는다.

## 완료 점검

workflow 종료 시 다음만 확인한다.

- Linear Status가 실제 단계와 일치하는가
- dependency가 다음 작업을 정확히 막거나 열어 주는가
- Cycle과 due date가 현재 약속과 일치하는가
- 장기 결정만 LLM Wiki로 승격했는가
- PR이 child에는 `Fixes`, parent에는 `Refs`를 사용했는가

# Linear 작업 관리 정책

## Agent Quick Route

- 새 issue/project 구조를 설계할 때: `Linear Issue 기본 단위`, `Parent/Child Issue 원칙`, `Issue 템플릿`만 읽는다.
- 작업 시작 issue를 찾을 때: `Agent 시작 규칙`과 `Workflow Phase 관리`만 읽는다.
- phase/status 전환이 필요할 때: `권장 상태 흐름`, `Workflow Phase 관리`만 읽는다.
- PR 연결 규칙이 필요할 때: `Branch와 PR Linking`만 읽는다.
- 토큰을 아껴야 할 때: 전체 문서를 다시 읽지 말고 이 Quick Route로 필요한 섹션만 연다.

## 목적

Mate의 현재 작업 상태는 Linear에서 관리한다.

LLM Wiki는 "무엇을 알고 있어야 하는가"를 담당하고, Linear는 "지금 무엇을 해야 하는가"를 담당한다.

이 분리는 중요하다. LLM Wiki에 진행 상태까지 계속 적으면 문서가 커지고, 완료된 작업과 현재 작업이 섞이며, test/review agent가 어느 slice까지 끝났는지 찾기 어려워진다. Linear는 상태, 담당, 우선순위, 다음 액션을 관리하는 데 더 적합하다.

## 역할 분리

| 구분 | 담당 도구 | 예시 |
| --- | --- | --- |
| 현재 할 일 | Linear | `업종/면허 제한 수집 API 연결` |
| 작업 상태 | Linear | Backlog, Todo, In Progress, Done |
| 담당/우선순위 | Linear | 담당 agent, 우선순위, 마감 |
| slice 체크리스트 | Linear issue 또는 현재 repo의 `tasks/*.md` | 구현 slice, 테스트 slice |
| 도메인 지식 | LLM Wiki | 참가가능지역의 의미, 업종/면허 용어 |
| 아키텍처 결정 | LLM Wiki ADR | Airflow를 수집 경로로 사용 |
| 반복 방지 lesson | LLM Wiki | long transaction 알림 설계 |
| 학습/블로그 초안 | LLM Wiki | Testcontainers 작동 원리 |

## Linear Issue 기본 단위

Linear issue는 너무 크면 안 된다.

좋은 issue는 하나의 논리적 slice를 담는다.

예:

- backend: `공고 업종/면허 제한 저장 모델 추가`
- backend: `면허 제한 source payload 정규화`
- pipelines: `나라장터 면허제한 API client 추가`
- pipelines: `면허제한 payload를 backend ingest API로 전달`
- docs: `업종/면허 제한 도메인 문서 보강`

나쁜 issue:

- `추천 기능 전부 만들기`
- `나라장터 전부 연동`
- `테스트 전부 작성`

## Parent/Child Issue 원칙

모든 작업에 parent issue를 만들 필요는 없다.

작은 단일 repo 작업은 issue 하나로 충분하다.

예:

- `backend: source payload collectionMode 저장`
- `pipelines: DAG import path 수정`
- `docs: Airflow LocalExecutor 설명 보강`

여러 repo, 여러 slice, 또는 통합 검증이 필요한 기능은 parent issue와 child issue로 나눈다.

예:

```text
Parent:
MAT-30 업종/면허 제한 기반 추천 후보 제공

Children:
MAT-31 pipelines: 면허제한 API 원본 수집
MAT-32 backend: 면허제한 source payload 정규화
MAT-33 backend: 업종 검색 색인 저장
MAT-34 backend: 추천 후보 API 업종 조건 반영
MAT-35 integration: 수집부터 추천 API까지 로컬 검증
MAT-36 docs: 업종/면허 수집 흐름 문서화
```

원칙:

- child issue는 가능하면 `한 repo + 한 review 가능한 slice`로 유지한다.
- parent issue는 기능 목표와 전체 진행 상황을 묶는 상위 컨텍스트다.
- child issue는 PR merge로 자동 종료해도 좋다.
- parent issue는 모든 child와 통합 검증이 끝난 뒤 수동으로 닫는다.

## Issue 템플릿

모든 issue는 최소한 Goal, Scope, Non-goals, Verification을 가져야 한다.

위험도가 낮은 단일 repo 작업은 기본 템플릿으로 충분하다. DB schema, API 계약, Airflow/backend 연동, 보안/운영 리스크가 있는 작업은 `Allowed Files / Areas`, `Forbidden Files / Areas`, `Contracts`, `Risk Checklist`를 추가한다.

### 단일 Repo Slice Issue

```md
## Goal
이 작업으로 달성할 목표를 한두 문장으로 적는다.

## Scope
이번 issue에서 포함하는 범위.
- 

## Non-goals
이번 issue에서 하지 않을 것.
- 

## Repo
- mate-backend

## References
- LLM Wiki:
- Parent issue:
- Related issue:

## Acceptance Criteria
- [ ] 
- [ ] 
- [ ] 

## Verification
- [ ] 어떤 테스트/명령/수동 확인으로 검증할지

## Done When
- [ ] Scope 완료
- [ ] Non-goals 침범 없음
- [ ] Verification 완료 또는 미실행 사유 기록
- [ ] 필요한 lesson/wiki 업데이트 판단 완료

## PR Linking
- PR body: `Fixes MAT-xx`
```

### 위험 작업 추가 필드

DB schema, API 계약, cross-repo 연동, 운영 정책, 보안에 영향을 주는 issue에는 다음 필드를 추가한다.

```md
## Allowed Files / Areas
수정 가능한 파일/영역.
- 

## Forbidden Files / Areas
수정하면 안 되는 파일/영역.
- 

## Contracts
영향받는 API, DB, event, DAG, cross-repo 계약.
- 없음 / 있음:

## Risk Checklist
- [ ] external IO inside transaction 없음
- [ ] retry/idempotency 영향 없음 또는 설명함
- [ ] secret/logging 노출 없음
- [ ] 새 dependency 없음 또는 이유 설명함
- [ ] cross-repo 변경 필요 없음 또는 관련 issue 링크함
```

### Parent Feature Issue

```md
## Goal
이 기능이 사용자/서비스 관점에서 무엇을 가능하게 하는지 적는다.

## Background
왜 이 기능이 필요한지, 도메인 맥락을 적는다.

## Child Issues
- [ ] pipelines:
- [ ] backend:
- [ ] frontend:
- [ ] docs:
- [ ] integration:

## Overall Acceptance Criteria
- [ ] 모든 child issue 완료
- [ ] 필요한 통합 검증 완료
- [ ] 관련 LLM Wiki 문서 갱신

## References
- LLM Wiki:
- Design doc:
- API doc:

## PR Linking
- Child PRs should use `Refs MAT-parent`
- Parent is closed manually after all child issues are complete.
```

### Cross-Repo Integration Issue

```md
## Goal
여러 repo 변경이 실제로 함께 동작하는지 확인한다.

## Scenario
예:
Airflow가 나라장터 원본 payload를 저장한다.
Backend가 source payload를 정규화한다.
추천 API에서 정규화된 데이터를 조회한다.

## Repos
- mate-pipelines
- mate-backend

## Preconditions
- [ ] MAT-xx 완료
- [ ] MAT-yy 완료

## Steps
- [ ] 
- [ ] 
- [ ] 

## Expected Result
- 

## Evidence
- 실행 로그:
- API 응답:
- DB 확인:

## PR Linking
- 보통 PR 없이 검증 issue로 닫을 수 있다.
- 코드 수정이 생기면 별도 child issue를 만든다.
```

## Branch와 PR Linking

작업 브랜치는 Linear issue key를 포함한다.

```text
<type>/<MAT-123>-<short-description>
```

예:

```text
feature/MAT-32-source-payload-normalization
fix/MAT-41-source-payload-status
docs/MAT-52-linear-workflow
chore/MAT-60-harness-update
```

PR 제목에도 Linear issue key를 포함한다.

```text
MAT-32: source payload 정규화
```

PR 본문은 issue 관계에 따라 다르게 쓴다.

```text
Fixes MAT-32
Refs MAT-30
```

의미:

- `Fixes MAT-32`: 이 PR이 MAT-32 child issue를 완료한다. Linear GitHub integration이 켜져 있으면 merge 후 Done으로 이동할 수 있다.
- `Refs MAT-30`: 이 PR은 MAT-30 parent issue와 관련 있다. parent를 닫지는 않는다.

단일 issue가 한 PR로 끝나는 경우는 `Fixes MAT-xx`만 사용한다.

여러 repo가 걸린 기능에서는 각 child PR에 `Fixes MAT-child`, `Refs MAT-parent`를 함께 사용한다.

## GitHub 연동 상태

GitHub Autolink는 `mate-pjt` organization의 주요 repo에 설정되어 있다.

적용 repo:

- `mate-pjt/mate-backend`
- `mate-pjt/mate-pipelines`
- `mate-pjt/mate-docs`

Autolink 설정:

```text
key_prefix: MAT-
url_template: https://linear.app/mate-pjt/issue/MAT-<num>
```

따라서 GitHub PR, commit, Markdown에서 `MAT-32` 같은 문자열은 Linear issue 링크로 표시된다.

단, Autolink는 "링크 표시" 기능이다. PR 생성/merge와 Linear issue 상태 자동 변경을 위해서는 Linear의 GitHub Integration이 별도로 켜져 있어야 한다.

Linear GitHub Integration이 켜져 있으면 다음 흐름을 기대할 수 있다.

```text
PR body: Fixes MAT-32
PR merge
-> Linear MAT-32 Done 이동 가능
```

integration 연결 여부는 GitHub organization 설치 앱 또는 Linear Settings > Integrations > GitHub에서 확인한다.

## 권장 상태 흐름

```mermaid
flowchart LR
    A["Backlog<br/>언젠가 할 일"] --> B["Todo<br/>하기로 정한 일"]
    B --> C["In Progress<br/>design/implement/test/review/inspect 진행 중"]
    C --> D["Done<br/>작업 완료"]
```

실제 Linear workflow 이름이 다르면 이 의미만 맞추면 된다.

workflow 단계는 Linear status로 과하게 쪼개지 않는다.

implement, test, review, inspect 같은 단계는 issue comment, task 문서, 실제 git diff로 파악한다.

Git 작업과 PR 생성은 사용자가 명시적으로 요청한 workflow에서만 수행한다. inspect workflow는 최종 QC를 통과한 뒤 사용자 승인을 받아 commit, push, PR 생성을 수행할 수 있다.

## Workflow Phase 관리

Linear의 `Status`는 큰 흐름만 표현한다.

```text
Todo        = 아직 실행 전
In Progress = implement/test가 진행 중이거나 다음 workflow 대기 중
In Review   = review/inspect/PR 준비 단계
Done        = 완료된 child issue
```

implement, test, review, inspect 같은 세부 단계는 Status를 새로 많이 만들기보다 `phase:*` 라벨 또는 짧은 Linear comment로 표현한다.

추천 라벨:

```text
phase:design
phase:implement
phase:test
phase:review
phase:inspect
phase:pr
```

원칙:

- 한 issue에는 phase label을 하나만 둔다.
- workflow agent는 시작 전 현재 phase가 자기 workflow와 맞는지 확인한다.
- workflow agent는 시작 시 Linear 상태와 phase label을 자기 단계로 맞춘다.
- workflow agent는 완료 시 다음 workflow phase로 넘긴다.
- 자동으로 parent issue를 Done으로 옮기지 않는다.
- `current-focus`는 현재 capability와 바로 실행할 child issue에만 붙인다.

예시 흐름:

```text
Todo + phase:implement
-> implement 시작: In Progress + phase:implement
-> implement 완료: In Progress + phase:test
-> test 완료: In Progress + phase:review
-> review 완료: In Review + phase:inspect
-> inspect/QC 통과: In Review + phase:pr
-> PR merge: Done
```

이렇게 하면 Linear 목록에서 큰 상태와 다음에 실행할 workflow를 동시에 볼 수 있다.

단, phase label을 관리할 수 없는 상황이면 각 workflow 종료 시 Linear comment에 아래처럼 짧게 남긴다.

```text
Implement completed. Next workflow: test.
Validation: ./gradlew test passed.
```

## Workflow별 Linear 사용 원칙

### design workflow

- Parent issue와 child issue 구조를 제안한다.
- 목표, 범위, 비목표, 예상 slice를 정리한다.
- 현재 집중할 작업이 정해지면 `current-focus` 라벨을 parent issue와 바로 실행할 child issue에만 붙인다.
- 이전 focus가 끝났거나 다음 focus로 이동하면 기존 `current-focus` 제거를 제안한다.
- repo가 둘 이상 필요한 기능은 parent 아래에 repo별 child issue로 나누고 blocking 관계를 명시한다.
- 장기 결정은 LLM Wiki의 decision/domain/architecture 문서로 승격한다.
- 코드 구현이나 테스트 작성까지 확장하지 않는다.

### implement workflow

- Linear child issue 하나를 기준으로 작업한다.
- 시작 전 issue가 blocked가 아니고 구현 대상인지 확인한다.
- 시작 시 issue를 `In Progress + phase:implement`로 맞춘다.
- 구현 전략을 먼저 보고하고 사용자 승인을 받는다.
- slice마다 사용자가 직접 코드를 작성할지, agent가 적용할지 묻는다.
- 코드 수정과 slice-scoped validation만 수행한다.
- `tasks/implement.md`에는 구현 결과만 기록한다.
- 완료 시 issue를 `In Progress + phase:test`로 넘기고, Linear에는 "구현 완료, 테스트 대기" 수준의 짧은 상태만 남긴다.

### test workflow

- Linear issue와 실제 git diff를 보고 테스트 범위를 독립적으로 판단한다.
- 시작 전 issue phase가 `phase:test`인지 확인한다. 맞지 않으면 context mismatch 또는 phase update 필요를 보고한다.
- 시작 시 issue를 `In Progress + phase:test`로 맞춘다.
- implement agent의 handoff를 정답으로 사용하지 않는다.
- `tasks/test.md`에는 테스트 매트릭스와 실행 결과만 기록한다.
- 완료 시 issue를 `In Progress + phase:review`로 넘기고, Linear에는 "테스트 완료, 리뷰 대기" 또는 "테스트 blocked"를 짧게 남긴다.

### review workflow

- Linear issue, 실제 코드 diff, 테스트 diff, 설정 변경을 보고 리뷰 범위를 정한다.
- 시작 전 issue phase가 `phase:review`인지 확인한다. 맞지 않으면 context mismatch 또는 phase update 필요를 보고한다.
- 시작 시 issue를 `In Progress + phase:review`로 맞춘다.
- finding은 `tasks/review.md`에 기록한다.
- 반복될 가능성이 높은 문제만 LLM Wiki lesson으로 승격한다.
- 수정이 필요하면 사용자 승인 후 review-driven fix를 적용한다.
- 완료 시 미해결 P0/P1이 없으면 issue를 `In Review + phase:inspect`로 넘긴다.

### inspect workflow

- Linear issue 상태, task 문서, git diff, 테스트 상태를 최종 정합성 확인한다.
- 시작 전 issue phase가 `phase:inspect`인지 확인한다. 맞지 않으면 context mismatch 또는 phase update 필요를 보고한다.
- 시작 시 issue를 `In Review + phase:inspect`로 맞춘다.
- 최종 QC를 실행한다.
- conventional commit 메시지를 제안한다.
- 사용자 승인 후 commit, push, PR 생성을 수행한다.
- PR이 생성되면 Linear issue에 PR 링크와 QC 결과를 짧게 남긴다.
- PR이 준비되면 issue를 `In Review + phase:pr`로 넘긴다.
- PR 본문은 child issue에 `Fixes MAT-xx`, parent issue에 `Refs MAT-yy`를 사용한다.

## Task 파일 lifecycle

`tasks/implement.md`, `tasks/test.md`, `tasks/review.md`, `tasks/inspect.md`는 각 repo 안에서 workflow 간 맥락을 이어주는 scratch 문서다.

각 task 문서는 최상단에 `Handoff Summary`를 둔다.

다음 workflow는 이전 workflow의 task 문서 전체를 먼저 읽지 않고, `track` metadata와 `Handoff Summary`를 먼저 읽는다. summary가 없거나 실제 git diff와 충돌하거나 판단에 부족할 때만 필요한 detail 섹션을 읽는다.

inspect workflow가 PR 완료 시 task 파일을 자동 초기화하지는 않는다. 이유는 다음과 같다.

- inspect는 최종 QC와 commit/PR 준비를 담당하며, 코드/작업 문서 편집을 하지 않는 것이 역할이 선명하다.
- PR 직전에 task 파일을 초기화하면 검증 근거가 사라지거나, 기능 변경과 cleanup 변경이 섞인다.
- PR merge 이후 자동 cleanup을 커밋하면 기능과 무관한 noise commit이 생긴다.

대신 다음 원칙을 따른다.

- 새 track을 시작할 때 각 workflow는 자기 task 파일만 lifecycle preflight로 정리한다.
- `active_track`과 자기 `tasks/*.md`의 `track`이 다르고, 이전 track이 닫힌 상태라면 그 workflow가 자기 문서만 새 track 기준으로 교체한다.
- 다른 workflow의 task 파일은 대신 정리하지 않는다.
- 전체 task 파일 초기화가 필요하면 별도 harness/docs cleanup 작업으로 수행한다.

## Agent 시작 규칙

각 workflow agent는 시작할 때 다음 순서로 확인한다.

1. 사용자 메시지, 현재 대화, 현재 브랜치명에서 Linear issue key/title을 확인한다.
2. 브랜치명에 `MAT-123` 같은 issue key가 있으면 해당 Linear issue를 현재 작업으로 사용한다.
3. 사용자와 브랜치에서 issue를 찾지 못하면 바로 멈추지 말고 Linear에서 후보를 추론한다.
   - implement workflow는 `current-focus` + 현재 repo label + blocked 아님 이슈를 우선 찾는다.
   - test/review/inspect workflow는 `current-focus`, 현재 repo label, 실제 `git diff`, `active_track`을 함께 보고 대상 후보를 찾는다.
   - 후보가 하나면 그 이슈를 진행 후보로 보고하고 사용자 확인을 받는다.
   - 후보가 여러 개면 우선순위, blocking 관계, parent/child 순서, 변경 파일과의 연결 근거를 보여주고 선택을 요청한다.
4. 위 방법으로도 Linear issue를 찾지 못하면 "현재 작업 상태의 원천이 없다"고 보고하고, issue 생성 또는 지정을 제안한다.
5. `../mate-docs/llms.md`에서 해당 작업에 필요한 도메인/아키텍처 문서를 찾는다.
6. 현재 repo의 `implementation_plan.md`와 `tasks/*.md`가 Linear issue와 같은 작업을 가리키는지 확인한다.
7. 실제 `git status`, `git diff`, PR 상태와 Linear 상태가 충돌하면 먼저 context mismatch로 보고한다.

Context budget:

- Linear는 상태판으로 사용한다. full issue fetch는 새 track 시작이나 정보 부족 시에만 한다.
- `implementation_plan.md`가 현재 Linear issue와 같은 `active_track`을 가리키면 Linear description을 다시 읽지 않는다.
- 세부 기준은 [Context Budget Policy](context-budget-policy.md)를 따른다.

중요한 제한:

- implement/test/review/inspect agent는 `current-focus`를 임의로 옮기지 않는다.
- parent issue는 child issue가 모두 끝났더라도 자동으로 닫지 않는다.
- parent 완료는 Done Criteria와 통합 상태를 확인한 뒤 사용자 승인으로 처리한다.
- PR 본문은 완료되는 child issue에 `Fixes MAT-xx`, 관련 parent issue에 `Refs MAT-yy`를 사용한다.

## Agent 종료 규칙

작업 종료 시 agent는 다음을 정리한다.

- Linear에서 상태를 바꿔야 하는지
- Linear issue에 남길 짧은 결과 요약이 있는지
- LLM Wiki에 승격할 장기 지식이 생겼는지
- repo의 `tasks/*.md`가 현재 workflow의 scratch 기록으로 충분한지

Linear에 남길 내용은 짧아야 한다.

예:

```text
Implemented backend list/detail query API.
Tests: controller/service/persistence focused tests passed.
Next: test workflow
```

inspect 이후 예:

```text
QC passed.
Commit: feat: add bid notice query API
PR: mate-backend#6
```

LLM Wiki에 남길 내용은 오래 남을 이유가 있어야 한다.

예:

- "정정공고 제외 필터는 1차 MVP에서 제외한다" 같은 제품 결정
- "Airflow는 도메인 테이블을 직접 쓰지 않고 backend ingest API만 호출한다" 같은 repo 경계
- "source payload 부분 실패는 정상 item 저장, 오류 item 별도 기록으로 처리한다" 같은 운영 정책

## `workboard` 처리

기존 `workboard/` 파일은 삭제하지 않는다.

다만 앞으로는 현재 상태의 원천으로 사용하지 않는다. Linear 도입 전 합의와 진행 흐름을 확인해야 할 때만 archive로 참고한다.

새로운 작업판은 `workboard`에 만들지 않는다.

## LLM Wiki Update Check와의 관계

Linear로 바뀌어도 Wiki Update Check는 유지한다.

단, 질문이 달라진다.

1. 이 작업에서 장기적으로 남길 결정이 생겼는가?
2. 같은 문제가 다시 발생하면 비용이 큰 lesson이 있는가?
3. backend와 pipelines 모두 알아야 하는 계약이나 경계가 바뀌었는가?
4. 기능 해설서나 학습 노트로 남기면 이후 개발, 면접, 블로그에 재사용할 내용이 있는가?
5. 비개발자나 새 동료가 이해해야 할 도메인 합의가 생겼는가?

현재 진행 상태만 바뀐 경우에는 Linear만 업데이트한다.

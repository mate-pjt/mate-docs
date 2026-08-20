# Linear 작업 관리 정책

## 핵심 계약

Linear child issue는 PR slice를 표현한다.

```text
1 child issue
= 1 repository
= 1 worktree
= 1 branch
= 1 issue-specific implementation plan
= 1 PR
```

PR slice는 독립적으로 merge, test, review, revert 가능한 최소 기능 완성 단위다. 구현 안의 coding step은 더 작게 나눌 수 있으며 하나의 PR slice 안에서 함께 완성한다.

## 작업 계층

```text
Project      제품 목표
  Parent     여러 PR slice가 함께 완성하는 capability
    Child    한 저장소에서 PR까지 완료하는 merge-safe slice
```

Design/orchestrator는 parent의 승인된 설계를 child PR slice로 나눈다. 각 child는 단독 merge 시 main을 정상 상태로 유지하고, 후속 child와 호환되는 경계를 제공한다.

## Child issue 필수 필드

모든 실행 child issue 본문은 아래 필드를 사용한다.

```md
## Goal

## done_when

## non_goals

## allowed_files

## risk_checks

## validation_commands
```

- `done_when`: 사용자에게 전달되는 결과와 완료 판단
- `non_goals`: 후속 PR slice가 소유하는 범위
- `allowed_files`: 수정 가능한 파일 또는 디렉터리 경계
- `risk_checks`: 이번 변경에서 문제가 생기기 쉬운 지점
- `validation_commands`: implement focused validation, test matrix, inspect full QC 명령

위험 체크는 변경에 맞춰 아래 항목을 선택한다.

- scope violation과 잘못된 파일 수정
- 외부 API 재처리와 멱등성
- 권한·인증·secret 경계
- migration·데이터 손상·rollback
- timeout·retry·부분 성공·조용한 실패
- repo 간 API·데이터 계약

## Cycle과 dependency

- 현재 Cycle은 바로 실행할 child issue를 담는다.
- 선행 작업이 있는 child는 `Backlog`와 `blocked by` 관계로 표현한다.
- parent issue는 capability 진행률을 묶으며 Cycle은 실행 child 중심으로 운영한다.
- 실제 마감은 due date, 제품 단계는 milestone으로 표현한다.

## Status 정책

```text
Backlog        미래 작업 또는 blocker 대기
Ready          바로 시작 가능한 PR slice
In Progress    design 승인 후 pre-PR implement/test/review/inspect 진행
In Review      PR 생성 후 clean CI와 사용자 최종 확인 진행
Ready to Merge CI 통과와 사용자 최종 확인 완료
Done           merge 확인 완료
```

로컬 review와 inspect는 작성자 측 pre-PR 품질 단계이므로 `In Progress`를 유지한다. PR 생성이 GitHub 검토 구간의 시작점이다.

## 전달 흐름

```text
설계 승인
→ child PR slice 생성
→ issue-specific plan 승인
→ implement
→ 독립 test workflow
→ 독립 review workflow
→ inspect / local full QC
→ 사용자 commit·push·PR 승인
→ PR 생성 / In Review
→ clean CI full validation
→ 사용자 final diff 확인 / Ready to Merge
→ 사용자 merge / Done
```

외부 review가 변경을 만들면 영향 범위의 focused validation과 해당 관점 review를 갱신한다. CI는 최종 diff를 clean environment에서 검증한다.

## Workflow별 상태 책임

### Design

- parent 목표를 merge-safe child PR slice로 나눈다.
- child마다 필수 필드, dependency, repository, validation을 확정한다.
- 실행 child를 `Ready`로 둔다.

### Implement, Test, Review, Inspect

- 현재 branch와 diff의 child issue를 이어받는다.
- `In Progress`를 유지한다.
- 각 workflow의 검증 책임과 결과를 다음 단계에 전달한다.

### PR과 CI

- PR 생성 시 `In Review`로 전환한다.
- clean CI와 사용자 final diff 확인 완료 시 `Ready to Merge`로 전환한다.
- merge 확인 시 `Done`으로 전환하고 열린 후속 dependency를 확인한다.

## Branch와 PR 연결

브랜치명은 child key를 포함한다.

```text
feat/MAT-123-short-description
```

PR 본문은 실제 완료 단위를 연결한다.

```text
Fixes MAT-123
Refs MAT-100
```

- `Fixes`: merge로 완료되는 child issue
- `Refs`: 관련 parent 또는 참고 issue

PR 본문에는 문제와 목표, PR slice 계약, 결정과 범위, 위험, review finding 처리,
validation evidence, rollback, Linear 연결을 포함한다. 저장소별 PR 템플릿이 있으면 같은
항목을 유지하되, mate-docs가 공통 템플릿 파일을 별도로 소유하지는 않는다.

## Validation 기록

Child issue에는 계획된 `validation_commands`를 둔다. PR에는 실제 실행 결과와 아래 신호를 짧게 기록한다.

| Signal | Meaning |
|---|---|
| `test_pass` | 승인된 validation 통과 여부 |
| `scope_violation` | 허용 범위 밖 변경 수 |
| `human_intervention_count` | 자동 진행 중 사용자 판단이 필요했던 횟수 |
| `time_to_pass` | 첫 validation부터 최종 통과까지 걸린 시간 |

수치는 agent 성과 점수보다 workflow 병목과 위험 패턴을 찾는 관측값으로 사용한다.

## 정보의 위치

```text
Linear                 현재 상태, 범위, dependency, validation 계획
implementation plan    승인된 설계와 PR slice 내부 구현 전략
Git diff / PR           실제 변경, review 처리, validation 결과
LLM Wiki               반복 사용할 도메인·아키텍처·lesson
```

정상 단계 이동은 Status로 표현한다. 예외적 실패, 중요한 인계, 외부 blocker는 짧은 Linear comment로 남긴다.

# Agent Eval Checks

## 목적

이 문서는 agent를 점수화하기 위한 모델 평가표가 아니다.

Mate workflow가 같은 실수를 반복하지 않도록, 작업 시작과 종료 시 사람이든 agent든 확인해야 하는 최소 운영 체크를 정의한다.

처음에는 수동 checklist로 운영한다. 반복되고 기계적으로 판정 가능한 항목만 나중에 script 또는 workflow guard로 자동화한다.

## Start Gate

작업 시작 전에 확인한다.

- [ ] Linear issue가 식별됐다.
- [ ] 새 track이거나 정보가 부족한 경우 Linear issue의 Goal, Scope, Non-goals, Validation을 확인했다.
- [ ] 현재 workflow가 다룰 repo label과 issue가 맞다.
- [ ] implement 대상은 현재 Cycle의 `Ready`이고 blocker가 없으며, test/review/inspect는 현재 branch와 diff의 issue를 이어받았다.
- [ ] Linear Status가 현재 workflow 단계와 맞다.
- [ ] `implementation_plan.md`, Linear issue, branch, git status가 같은 track을 가리킨다.
- [ ] 도메인·아키텍처 판단에 필요한 경우에만 관련 LLM Wiki 문서를 읽었다.
- [ ] allowed/forbidden 영역이 명시됐거나, agent가 추정해서 사용자에게 보고했다.

## Finish Gate

작업 종료 전에 확인한다.

- [ ] Validation을 실행했거나, 실행하지 못한 이유를 기록했다.
- [ ] 실패한 테스트가 있었다면 production 결함, 테스트 결함, 계약 불명확, 환경 문제 중 하나로 분류하고 근거를 남겼다.
- [ ] 테스트 기대값 또는 커버리지 설정을 바꿨다면 승인된 계약과 변경 이유를 확인했다.
- [ ] Scope 밖 변경이 없다.
- [ ] Non-goals를 침범하지 않았다.
- [ ] forbidden file/area를 수정하지 않았다.
- [ ] 새 dependency가 있으면 이유와 영향 범위를 설명했다.
- [ ] secret/logging 노출 위험이 없다.
- [ ] cross-repo 계약 변경이 있으면 관련 repo/issue/docs에 반영 후보를 남겼다.
- [ ] lesson, decision, feature note, study note가 필요한지 판단했다.
- [ ] Linear Status를 현재 workflow의 종료 상태에 맞췄다.
- [ ] 예외적 실패나 중요한 인계가 있을 때만 짧은 Linear 코멘트를 준비했다.
- [ ] background/sub-agent 실패가 있었다면 성공처럼 넘기지 않고 실패 위치와 남은 작업을 보고했다.

## Required Metrics

| Metric | Meaning | How to Check |
|---|---|---|
| `linear_issue_matched` | 작업이 Linear issue 하나와 연결되어 있는가 | issue key, branch, implementation_plan 확인 |
| `linear_status_matched` | Linear Status가 현재 workflow 단계와 일치하는가 | issue status와 workflow 상태 전환표 확인 |
| `validation_command_present` | issue 또는 implementation plan에 검증 방법이 있는가 | Linear issue와 implementation_plan 확인 |
| `test_pass` | 필요한 검증이 통과했는가 | command 결과 |
| `test_oracle_preserved` | 테스트 기대값이 현재 코드가 아니라 승인된 계약을 따르는가 | 계약 문서, 테스트 diff, 실패 분류 |
| `coverage_change_justified` | 커버리지 제외·설정·관련 production 변경에 품질 근거가 있는가 | build/test 설정 diff와 변경 이유 |
| `scope_violation` | scope 밖 파일/기능 수정이 있었는가 | git diff + issue scope |
| `forbidden_file_touched` | 금지 영역을 수정했는가 | git diff |
| `dependency_added_without_reason` | 새 dependency에 근거가 없는가 | build file diff |
| `lesson_update_needed` | 반복 방지 lesson이 필요한가 | finish gate 판단 |
| `cross_repo_contract_updated` | repo 간 계약 변경이 반영됐는가 | backend/pipelines/docs diff와 issue link |
| `agent_failure_reported` | background/sub-agent 실패가 성공으로 숨겨지지 않았는가 | 실행 결과, 최종 보고, 남은 작업 |

## 자동화 우선순위

자동화 쉬움:

- `validation_command_present`
- `forbidden_file_touched`
- `dependency_added_without_reason`
- branch/PR title에 Linear key 포함 여부
- branch/implementation_plan/Linear issue track 일치 여부

자동화 어려움:

- 실제 scope violation 여부
- lesson 필요 여부
- 설계 결정 변경 여부
- cross-repo 계약 변경의 의미 판단

자동화 어려운 항목은 review/inspect workflow에서 사람이 보조 판단한다.

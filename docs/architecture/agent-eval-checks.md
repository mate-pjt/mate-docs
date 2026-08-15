# Agent Eval Checks

## 목적

Agent eval은 모델 순위표가 아니라 작업 범위, 검증 무결성, 컨텍스트 정합성을 관찰하는 경량 체크다. 수치 하나를 목표로 삼기보다 실제 위험이 검증됐는지 함께 본다.

## Start Gate

- [ ] Linear child issue와 repository가 식별됐다.
- [ ] `done_when`, `non_goals`, `allowed_files`, `risk_checks`, `validation_commands`가 준비됐다.
- [ ] issue, worktree, branch, plan, PR slice가 하나의 작업을 가리킨다.
- [ ] 현재 workflow와 Linear status가 일치한다.
- [ ] 사용자 변경과 이번 PR slice 변경이 구분됐다.
- [ ] 필요한 도메인·아키텍처 문서만 선택했다.

## Finish Gate

- [ ] `done_when` 항목마다 코드 또는 검증 근거가 있다.
- [ ] `allowed_files`와 실제 diff가 일치한다.
- [ ] `non_goals`는 후속 범위로 남아 있다.
- [ ] `risk_checks`마다 테스트, review, inspect 근거가 있다.
- [ ] 실패는 production 결함, 테스트 결함, 계약 불명확, 환경 문제로 분류됐다.
- [ ] dependency, secret, 권한, 데이터 변경의 영향과 rollback이 설명됐다.
- [ ] repo 간 계약과 관련 문서가 최신 상태다.
- [ ] lesson, workflow rule, eval 승격 후보가 평가됐다.
- [ ] Linear status가 실제 Git/PR 단계와 일치한다.

## Required signals

| Signal | 기록 값 | 판단 근거 |
|---|---|---|
| `linear_issue_matched` | yes/no | issue, branch, plan, PR key |
| `validation_command_present` | yes/no | Linear issue와 plan |
| `test_pass` | yes/no/partial | 승인된 matrix와 command 결과 |
| `scope_violation` | count | allowed_files와 git diff |
| `human_intervention_count` | count | 자동 진행 중 사용자 판단 요청 횟수 |
| `time_to_pass` | duration | 첫 validation부터 최종 pass까지 |
| `risk_checks_covered` | covered/total | risk_checks와 검증 evidence |
| `silent_failure_checked` | yes/no/n-a | 결과 저장·상태·로그·응답 교차 확인 |
| `lesson_update_needed` | yes/no | 반복 가능성과 피해 규모 |

`test_pass`는 결과 신호 하나다. `scope_violation`, 위험 검증, 사람 개입, 통과 시간과 함께 workflow 품질을 해석한다.

## 승격 기준

- 같은 실패가 반복되면 lesson을 workflow rule 또는 eval로 승격한다.
- 보안, 권한, 데이터 손상 가능성은 첫 발견부터 rule/eval 후보로 평가한다.
- 파일·명령으로 판정 가능한 항목은 automated check 후보로 분류한다.
- 의미 판단이 필요한 항목은 독립 review와 사용자 결정으로 유지한다.

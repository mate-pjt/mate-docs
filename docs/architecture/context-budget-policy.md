# Context Budget Policy

Mate는 현재 결정을 내리는 데 필요한 가장 작은 근거부터 읽는다.

```text
Linear                 현재 PR slice와 상태
implementation plan    승인된 설계와 구현 전략
LLM Wiki               장기 도메인·아키텍처 지식
git diff               실제 변경
PR                     결정, review 처리, validation evidence
```

## Evidence ladder

```text
사용자 요청
→ branch / Linear key
→ issue status·repo·dependency
→ plan metadata
→ git status --short
→ git diff --stat
→ git diff --name-only
→ path-scoped diff
→ 관련 full file
→ 관련 장기 문서
```

현재 판단이 완료되는 단계에서 읽기를 마친다.

## Linear

- 새 PR slice 시작 시 child issue의 필수 필드를 읽는다.
- 이어지는 workflow는 key, status, dependency, validation 결과를 확인한다.
- 단계 전환은 Status, 예외적 인계는 짧은 comment로 기록한다.

## Files and logs

- 큰 파일은 `rg`와 필요한 line 구간으로 위치를 찾는다.
- diff는 stat, name-only, path-scoped 순서로 펼친다.
- 실패 로그는 실패 테스트 이름, 첫 원인, 관련 stack 구간을 우선 확인한다.
- 성공 로그는 command와 종료 결과를 짧게 보존한다.

## Workflow handoff

각 workflow는 같은 Linear child issue를 이어받고 실제 code와 diff를 독립적으로 판단한다.

- design: 필요한 도메인 근거를 plan에 압축
- implement: 관련 package와 existing pattern 중심
- test: diff, 계약, risk_checks, focused validation 중심
- review: 실제 diff, validation evidence, 책임·보안 경계 중심
- inspect: full QC command, PR template, Linear status 중심

## 규칙 배치

- `AGENTS.md`: repository 전체의 안전 경계와 workflow 진입점
- `.agents/rules`: 언어, 프레임워크, 도메인, 인프라 불변식
- `.agents/workflows`: design, implement, test, review, inspect 단계 계약
- `.agents/skills`: 특정 작업을 수행할 때만 필요한 실행 지침

규칙은 실제 적용 범위에 가장 가까운 파일이 소유한다. 상위 문서는 공통 경계만 유지하고, 단계·기술별 세부사항은 해당 workflow와 rule에서 읽는다.

## Multiple agents

병렬 작업은 서로 독립된 child issue와 파일 경계를 가진 경우에 사용한다. 하나의 child issue는 하나의 책임 범위와 최종 취합 지점을 유지한다. 구현, 테스트, 리뷰의 역할 분리는 같은 PR slice를 순차적으로 검증하는 데 사용한다.

독립 reviewer에는 구현자의 긴 추론을 전달하는 대신 아래 근거를 전달한다.

- Linear child의 계약과 risk checks
- 실제 diff와 관련 코드
- validation command와 실행 결과
- 검토가 필요한 주장과 증거

이 구조는 reviewer가 구현 결론을 그대로 따라가는 현상을 줄이고, 검증에 필요한 컨텍스트만 유지한다.

## High-risk expansion

아래 변경은 정확성을 위해 관련 근거를 넓게 읽는다.

- migration, delete, restore, backfill
- 인증, 권한, secret, 개인정보
- cross-repo API·데이터 계약
- 외부 API 재처리와 운영 장애 복구
- 동시성, transaction, 데이터 보존

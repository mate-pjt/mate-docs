# Test Workflow Matrix Guide

Test workflow는 현재 PR slice의 위험을 독립적으로 분석하고 승인된 매트릭스를 구현한다.

## Test oracle

기대 결과는 아래 근거 순서를 따른다.

1. 승인된 도메인 규칙, ADR, API 계약, 인수 조건
2. 외부 시스템 계약, DB 제약, 보안·운영 불변식
3. 현재 production 동작
4. 기존 테스트

Production code와 기존 테스트는 검증 대상이다. 계약 차이는 사용자 결정이 필요한 항목으로 분류한다.

## PR slice 범위

Test workflow는 child issue의 `done_when`, `risk_checks`, `validation_commands`, 실제 diff를 사용한다. 실행 명령은 현재 PR slice의 승인된 시나리오를 대상으로 한다.

```text
implement  coding-step focused validation
test       PR-slice approved matrix
review     finding이 요구하는 focused validation
inspect    repository full QC
PR CI      clean environment full validation
```

## 위험 중심 시나리오

테스트 개수와 커버리지 수치는 관측 신호다. 테스트 매트릭스는 문제가 생기는 지점을 직접 검증한다.

- 핵심 기능과 도메인 불변식
- scope boundary와 allowed file 영향
- 외부 API retry, rate limit, 재처리, 멱등성
- 권한·인증·secret·개인정보
- migration, unique/check/FK, 동시성, 데이터 보존, rollback
- timeout, 부분 성공, 빈 결과, malformed payload
- 조용한 실패: 성공 응답·로그 뒤에 결과가 누락되는 경로
- repo 간 API·데이터 계약

P0/P1 위험과 핵심 불변식마다 반례, 경계값, 오류 시나리오 중 하나 이상을 연결한다.

## 실패 분류

| 분류 | 판단 | 다음 행동 |
|---|---|---|
| production 결함 | 계약과 테스트 기대가 일치하고 구현 동작이 다름 | 기대값을 유지하고 구현 수정 workflow로 전달 |
| 테스트 결함 | fixture, mock, setup, assertion이 계약을 잘못 표현 | 계약 근거와 함께 테스트 수정 |
| 계약 불명확 | 상위 근거가 충돌하거나 결과 정의가 비어 있음 | 사용자와 계약 확정 |
| 환경 문제 | 시간, 순서, DB, 외부 환경으로 결과가 흔들림 | 원인 격리와 재현 가능한 검증 구성 |

## 커버리지

커버리지는 검증 공백을 찾는 진단 신호로 사용한다. 위험 분기에는 의미 있는 assertion을 연결하고, 생성 코드와 기계적 코드는 근거가 있는 최소 범위로 분류한다. 설정 변경은 review와 inspect에서 숨겨지는 코드 범위를 확인한다.

## 매트릭스 형식

### 1단: 기능 검증

```text
기능 카테고리 | 계약/동작 | 위험 | 기존 검증 | 필요한 보강 | 위험도
```

### 2단: 테스트 실행

```text
기능 카테고리 | 시나리오 | 상태 | 유형 | 사전 조건→실행→검증 | 실패 시 의미 | 명령
```

- 상태: `기존 유지`, `기존 보강`, `신규`
- 유형: `단위`, `통합`, `회귀`, `계약`, `운영 경계`
- 시나리오는 대상과 결과를 구체적으로 표현한다.
- 명령은 class, module, path, tag 등 PR slice 범위를 드러낸다.

## 완료 보고

테스트 workflow는 아래 결과를 전달한다.

- 승인된 매트릭스 실행 결과
- 발견한 production 결함 또는 계약 질문
- PR slice 위험별 검증 근거
- inspect full QC에 필요한 repository command
- 남은 검증 공백과 후속 child issue 후보

# LLM Wiki 운영체계

## 목적

LLM Wiki는 미래의 개발자와 agent가 도메인·아키텍처 결정을 복원하는 장기 기억이다. 현재 상태는 Linear, 실제 변경과 검증 결과는 Git과 PR이 담당한다.

## 구조

```text
llms.md            진입점
docs/domain        제품·업무 용어와 불변식
docs/architecture  시스템 구조와 운영 정책
docs/decisions     중요한 선택의 배경과 결론
docs/features      기능 목적·설계·테스트·운영 해설
docs/lessons       반복 실패 방지 원칙
docs/study         서비스 기술·내부 동작·운영 가이드
Linear             PR slice 현재 상태
```

## Quick route

- 현재 할 일과 다음 행동: Linear child issue
- 현재 구현 합의: issue-specific implementation plan
- 현재 변경과 검증 결과: Git diff와 PR
- 도메인 의미와 장기 결정: `llms.md`에서 관련 문서 하나 선택
- 반복 실패의 방지 규칙: `docs/lessons`

## 기록 대상

- 함께 합의한 도메인 용어와 불변식
- 아키텍처 선택, 대안, tradeoff
- repo 간 API·데이터·운영 계약
- 기능 목적, 요구사항 해석, 핵심 설계, 테스트 전략
- 반복 비용이 큰 장애와 실수의 detection·prevention
- 프로젝트에 적용한 기술 개념과 학습 설명

## 다른 원천이 담당하는 정보

- Linear: 진행 상태, 담당, dependency, PR slice validation 계획
- implementation plan: 현재 child issue의 상세 설계와 coding step
- Git diff: 파일별 실제 변경
- PR: 결정 요약, review finding 처리, validation evidence, rollback
- 실행 로그: 명령 실행 환경과 CI artifact

## Wiki Update Check

Workflow 종료 시 아래 질문을 확인한다.

1. 장기적으로 다시 사용할 결정이 생겼는가?
2. 같은 실패의 반복 비용이 큰가?
3. 보안·권한·데이터 손상 가능성이 드러났는가?
4. repo 간 계약이 바뀌었는가?
5. 기능 해설 또는 학습 자료로 재사용할 가치가 있는가?

해당 항목은 domain, architecture, decision, feature, lesson, study 중 소유 문서에 반영한다. 현재 상태와 실행 결과는 Linear와 PR에 반영한다.

## Lesson 승격

```mermaid
flowchart LR
    A["실패 또는 교훈"] --> B["lesson: 원인·탐지·예방"]
    B --> C["workflow checklist"]
    C --> D["rule / eval"]
    D --> E["automated check"]
```

| 단계 | 적용 기준 | 예시 |
|---|---|---|
| lesson | 판단 과정과 맥락 보존이 중요함 | 외부 API 특수 응답, transaction 함정 |
| workflow checklist | 시작·종료 확인으로 예방 가능 | validation 누락, plan/diff mismatch |
| rule/eval | 반복 가능성이 높거나 피해가 큼 | scope violation, 권한 우회, 데이터 손상 |
| automated check | 파일·명령으로 안정적 판정 가능 | Linear key, allowed path, validation command |

같은 실패의 반복, 보안 위험, 데이터 손상, repo 간 계약 위반은 rule/eval 승격 후보로 즉시 평가한다.

## Lesson 구조

```md
## Problem
## Impact
## Root Cause
## Detection
## Prevention
## Escalation
```

`Escalation`은 현재 단계, trigger, owner surface, 다음 검증 방법을 담는다.

## 문서 작성 기준

- 도메인 용어는 실제 업무 의미와 예시를 함께 설명한다.
- 아키텍처 선택은 해결하려는 비즈니스·운영 문제와 연결한다.
- 결정된 계약과 열린 질문을 구분한다.
- 문서 링크는 일반 Markdown을 사용한다.
- `llms.md`는 반복 참조할 주요 문서의 짧은 색인으로 유지한다.

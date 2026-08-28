# Mate Engineering Guide

이 폴더는 Mate의 개발 작업과 장기 문서를 구분하는 공통 안내서다. 여기서는 작업 단계를 왜 나누는지, 어떤 정보가 어디에 있어야 하는지, 다음 사람이 이해할 문서를 어떻게 남기는지를 설명한다.

정확한 명령, 승인 gate, 편집 가능 범위와 저장소별 제약은 이 폴더에서 복제하지 않는다. 작업 대상 저장소의 `AGENTS.md`와 그 문서가 가리키는 `.agents/workflows`, `.agents/policies`가 실행 지침의 원천이다. 저장소에 단계형 workflow가 없다면 공통 문서를 근거로 단계를 새로 강제하지 않고 해당 저장소의 `AGENTS.md`를 따른다.

## 먼저 찾을 문서

| 알고 싶은 것 | 읽을 문서 |
| --- | --- |
| 현재 일의 상태와 장기 문서의 경계를 어떻게 나누는가 | [작업 관리와 정보의 소유권](work-management.md) |
| design, implement, test, review, inspect를 왜 분리하는가 | [Agent workflow 이해하기](agent-workflow.md) |
| domain, runtime, ADR, lesson, research 중 무엇을 써야 하는가 | [Engineering 문서 작성 가이드](documentation.md) |

## 정보의 원천

| 질문 | 가장 먼저 확인할 곳 | 이유 |
| --- | --- | --- |
| 지금 무엇을 하며 다음 일은 무엇인가 | Linear | 우선순위, 의존성, 담당과 진행 상태가 계속 바뀐다. |
| 이 저장소에서 어떻게 작업하는가 | 대상 repo의 `AGENTS.md`와 연결된 workflow·policy | 저장소마다 기술, 위험과 승인 방식이 다르다. |
| 제품이 실제로 어떻게 동작하는가 | 소유 repo의 코드·테스트·설정 | 실행되는 계약은 구현이 결정한다. |
| 왜 이런 경계와 결정을 택했는가 | `mate-docs` | 여러 작업에서 다시 사용할 설명과 결정 이유를 보존한다. |
| 어떤 변경과 검증이 실제로 있었는가 | Git diff, commit, PR과 CI | 변경 시점의 증거를 보존한다. |

한 문서가 이 역할을 모두 대신하려 하면 곧 낡는다. 특히 이 저장소는 현재 구현 순서, 진행률, 담당자나 다음 작업을 관리하지 않는다. 그런 질문은 Linear에서 확인한다.

## 이 폴더가 설명하지 않는 것

- 특정 저장소의 launcher나 검증 명령 사용법
- 진행 중인 issue 번호, 현재 상태와 작업 순서
- 한 PR에서 실행한 명령과 evidence 목록
- 현재 branch의 파일별 구현 계획

이 정보는 각각 repo harness, Linear, PR·CI, issue 전용 계획이 소유한다. 장기 문서에는 여러 작업 뒤에도 유효한 이유, 책임 경계, 도메인 의미와 반복 방지 원칙만 남긴다.

## 관련 진입점

- 제품과 저장소 전체 관계: [시스템 전체 구조](../overview/system-overview.md)
- 같은 말을 같은 뜻으로 쓰기: [Mate 용어집](../overview/terminology.md)
- 질문별로 필요한 문서만 찾기: [Mate 문서 라우터](../../llms.md)

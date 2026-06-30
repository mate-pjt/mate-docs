# Mate Docs

Mate 프로젝트의 공유 지식 저장소입니다.

이 저장소는 실행 로그나 현재 작업 상태를 남기기 위한 공간이 아닙니다. 오래 남아야 하는 도메인 지식, 아키텍처 결정, repo 간 합의, 기능 해설, 학습 기록을 관리합니다.

현재 해야 할 일, 담당, 상태, 다음 액션은 Linear에서 관리합니다. LLM Wiki는 Linear issue를 이해하는 데 필요한 배경 지식과 결정 이유를 제공합니다.

## 읽는 순서

1. [llms.md](llms.md)
2. [프로젝트 지도](docs/00-project-map.md)
3. 필요한 도메인/아키텍처/결정 문서
4. 현재 진행 중인 작업은 Linear에서 확인

## 문서 구분

- `docs/domain`: 나라장터, 공고, 업체, 자격조건 같은 도메인 지식
- `docs/architecture`: backend, pipelines, 데이터 흐름, 저장 정책
- `docs/decisions`: 중요한 결정의 배경과 결론
- `docs/features`: Mate 기능의 목적, 요구사항 해석, 핵심 설계, 구현 흐름, 테스트 전략
- `docs/lessons`: 문제 해결, 트러블슈팅, 재발 방지 원칙
- `docs/study`: 기술 개념 학습, 면접 답변, 블로그 초안
- `workboard`: Linear 도입 전 사용하던 과거 진행판 archive

## 독자 기준

도메인, 기획, 아키텍처, 의사결정, 기능 문서는 비개발자나 새 동료도 큰 맥락을 이해할 수 있게 작성합니다.

용어 정의, 실제 업무 의미, 예시, 결정 이유를 함께 남깁니다.

## Obsidian 사용

이 폴더를 Obsidian에서 vault로 열면 됩니다.

```text
Open folder as vault -> /Users/sanghoon/Desktop/shoon/project/mate/mate-docs
```

Markdown 파일 기반이므로 Codex, Claude, GitHub, Obsidian이 모두 같은 문서를 읽을 수 있습니다.

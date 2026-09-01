# LLM Wiki 영상 노트

이 문서는 사용자가 공유한 LLM Wiki 관련 영상들의 핵심 아이디어를 Mate 운영 방식으로 번역한 메모다.

## 참고 영상

- [클로드+LLM WIKI로 나만의 AI 세컨드 브레인 만들기](https://www.youtube.com/watch?v=ejlk74hWogc)
- [Karpathy's LLM Wiki - Full Beginner Setup Guide](https://www.youtube.com/watch?v=iXd0t60YmMw)
- [LLM Wiki가 망하는 진짜 이유](https://www.youtube.com/watch?v=GQtty9JOAUU)
- [카파시의 LLM Wiki로 나만의 AI 세컨드 브레인 만들기](https://www.youtube.com/watch?v=cNlvrU-KcRg)

## 공통 핵심

LLM Wiki는 파일을 업로드하고 질문하는 RAG식 사용과 다르다.

질문할 때마다 AI가 처음부터 검색해서 답하는 구조가 아니라, 반복해서 쌓인 지식이 wiki 문서로 남고 다음 작업에서 다시 사용되는 구조다.

## Mate에 적용할 해석

Mate에서는 LLM Wiki를 다음 용도로 사용한다.

- 도메인 합의 유지
- repo 간 경계 유지
- 반복되는 설계 논점 방지
- Linear issue를 이해하는 데 필요한 배경 지식 제공
- 서비스 기술과 운영 원리 설명 축적

## 실패하는 LLM Wiki 패턴

- 모든 대화를 다 저장한다.
- 목적 없이 문서를 많이 만든다.
- `AGENTS.md` 같은 실행 규칙과 장기 지식 문서를 섞는다.
- agent가 읽어야 할 진입점이 없다.
- 현재 진행 상태와 영구 지식이 섞인다.
- 정리 담당이 없어서 오래된 문서가 계속 쌓인다.

## Mate 운영 원칙

1. `AGENTS.md`는 짧고 강한 실행 규칙만 둔다.
2. `llms.md`는 LLM Wiki의 진입점으로 둔다.
3. 영구 지식은 `docs`에 둔다.
4. 현재 track 진행 상태는 Linear에 둔다.
5. 반복될 문제 해결 기록은 `docs/lessons`에 둔다.
6. 중요한 결정은 `docs/decisions`에 ADR로 둔다.
7. 단순 실행 로그는 남기지 않는다.

## Graph 관점

Obsidian이나 Graphify류 도구의 가치는 문서가 많아지는 것 자체가 아니라 연결을 드러내는 데 있다.

Mate에서 중요한 연결 예:

- 정정공고 -> 공고 필터 -> 사용자 신뢰
- source payload -> Airflow 수집 -> backend 정규화
- 참가가능지역 -> 업체 프로필 -> 추천 조건
- AI 파싱 -> 첨부파일 -> 비동기 job 상태

문서가 연결돼야 agent가 필요한 문서를 찾아갈 수 있다.

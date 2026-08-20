# Study Notes

이 폴더는 Mate를 개발하면서 배운 기술 개념을 프로젝트 맥락과 함께 정리하는 공간이다.

목표는 단순 기술 요약이 아니라, 실제 프로젝트 적용과 면접/블로그 설명까지 연결하는 것이다.

## 기록 기준

기록한다:

- 왜 이 개념을 공부했는가
- 처음 무엇이 헷갈렸는가
- 한 줄 정의
- 전체 그림과 단계별 실행 흐름
- 로우 레벨 동작 원리
- 코드 레벨 예시
- 디버깅/확인 방법
- 자주 헷갈린 점
- Mate 프로젝트 적용 방식
- 면접 답변 또는 블로그 문장

기록하지 않는다:

- 공식 문서의 단순 복붙
- 프로젝트와 연결되지 않는 일반론
- 일회성 명령 실행 로그

## 품질 기준

study 문서는 짧은 요약이 아니라 깊은 이해를 위한 글이어야 한다.

기본 목표는 "블로그에 거의 바로 올릴 수 있는 초안"이다.

따라서 단순 bullet 요약보다 다음 흐름을 우선한다.

- 독자가 왜 이 글을 읽어야 하는지 알려주는 도입
- 처음 헷갈렸던 질문
- 전체 그림
- 단계별 실행 흐름
- 로우 레벨 내부 동작
- 코드 레벨 예시
- 디버깅 방법
- 프로젝트 적용
- 면접 답변
- 결론

좋은 study 문서는 다음 질문에 답한다.

- 이 기술은 왜 필요한가?
- 겉으로 보이는 API 아래에서 실제로 어떤 컴포넌트들이 움직이는가?
- 시간 순서대로 어떤 일이 발생하는가?
- OS, 네트워크, 런타임, 라이브러리 경계에서는 무슨 일이 일어나는가?
- 내가 직접 디버깅하려면 어디를 봐야 하는가?
- Mate 프로젝트에서는 어디에 적용되는가?
- 면접에서 1분 안에 어떻게 설명할 수 있는가?

## 작성 톤

사람이 읽는 글처럼 쓴다.

기계적인 메모보다 "왜 이 문제가 헷갈리는지 -> 내부에서 실제로 무슨 일이 일어나는지 -> 그래서 어떻게 판단해야 하는지"의 흐름을 만든다.

단, 과장된 표현이나 근거 없는 일반화는 피한다.

## Backend

- [jOOQ와 JDBC Driver](backend/jooq-and-jdbc-driver.md)
- [Testcontainers 작동 원리](backend/testcontainers.md)
- [구조화 로깅과 MDC](backend/structured-logging-mdc.md)
- [여러 서버가 같은 작업을 처리하지 않게 만드는 DB 선점과 복구](backend/database-work-claim-and-recovery.md)

## Learning Roadmap

- [Mate Airflow → Backend 코드 완전 이해 로드맵](mate-airflow-backend-code-learning-roadmap.md)
- [Mate 블로그 글감 백로그](mate-blog-topic-backlog.md)

## Blog Drafts

- [Mate 블로그 초안 모음](blog/README.md)
- [Mate 블로그 글감 백로그](mate-blog-topic-backlog.md)

## Airflow

- [Airflow로 외부 API 수집을 운영 가능한 흐름으로 만드는 법](airflow-reliable-external-api-collection.md)

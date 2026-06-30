# Repo 구조와 역할

## mate-backend

사용자 API와 도메인 정규화를 담당한다.

주요 책임:

- 원본 payload ingest API 제공
- source payload 저장
- 나라장터 원본 데이터를 Mate 도메인 테이블로 정규화
- 공고 목록/상세/추천 API 제공
- 업체 프로필과 추천 조건 관리

## mate-pipelines

Airflow 기반 데이터 수집과 워크플로우를 담당한다.

주요 책임:

- 나라장터 API 주기 호출
- 수집 페이지 단위 request key 생성
- backend ingest API 호출
- 향후 첨부파일 다운로드, 텍스트 추출, AI 파싱 워크플로우 추가

## mate-docs

두 repo가 함께 보는 공유 지식 저장소다.

주요 책임:

- 도메인 용어 정리
- repo 간 역할 합의
- 중요한 설계 결정 기록
- Linear issue를 이해하는 데 필요한 장기 지식 관리

## 원칙

각 repo의 `AGENTS.md`는 해당 repo에서 일하는 agent의 행동 규칙을 담는다.

공유 도메인 지식은 각 repo에 복사하지 않고 `mate-docs`로 모은다.

현재 작업 상태, 담당, 다음 액션은 `mate-docs`가 아니라 Linear에서 관리한다.

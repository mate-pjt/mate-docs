# 프로젝트 전체 지도

## 제품 목표

Mate의 1차 목표는 시공업체가 자기 회사 조건에 맞는 나라장터 공고를 빠르게 찾도록 돕는 것이다.

이후 목표는 다음과 같다.

- 공고 추천
- 공고별 자격조건 해석
- 분석업체와 시공업체 매칭
- 전자계약 흐름
- 정부지원사업 등 관련 기회 추천

## Repo 구성

- `mate-backend`: 사용자 API, 도메인 정규화, 추천 API, 저장/조회 로직
- `mate-pipelines`: Airflow 기반 원본 수집, 원본 저장 요청, 향후 첨부파일/AI 파싱 워크플로우
- `mate-docs`: 두 repo가 공유하는 도메인/아키텍처/wiki

## 큰 데이터 흐름

```mermaid
flowchart LR
    A["나라장터 API"] --> B["mate-pipelines<br/>Airflow DAG"]
    B --> C["mate-backend<br/>Source Payload Ingest API"]
    C --> D["processing Job + raw source payload 저장"]
    D --> E["backend 비동기 정규화"]
    B --> R["readiness 확인"]
    E --> R
    E --> F["공고/업종/지역/자격조건 테이블"]
    F --> G["추천 API"]
```

## 핵심 도메인 흐름

Mate는 나라장터 원본 데이터를 바로 추천 API에서 사용하지 않는다.

먼저 원본을 보존하고, 그 다음 추천에 필요한 값만 도메인 테이블과 검색 색인으로 정리한다.

원본 저장과 정규화 실행은 분리한다. Airflow는 source payload를 전달하고, backend는 commit 이후 공통 processing Job을 비동기로 처리한다. Airflow는 readiness를 확인한 뒤 operation complete를 호출한다.

```mermaid
flowchart TD
    A["나라장터 원본<br/>공고 목록/상세/면허/지역"] --> B["Source Payload<br/>원본 JSON 보존"]
    B --> C["공고 기본 정보<br/>공고명, 기관, 기간, 금액"]
    C --> D["검색용 색인<br/>업종/면허, 참가가능지역, 금액/마감일"]
    D --> E["회사 프로필 매칭<br/>보유 면허, 소재지, 관심 조건"]
    E --> F["추천 후보 목록"]
```

상세한 도메인 설명은 [공고 추천 도메인과 데이터 적재 흐름](domain/bid-notice-recommendation-flow.md)을 본다.
공고별 업종/면허 제한의 AND/OR 해석은 [공고 면허제한 도메인](domain/bid-notice-license-limit.md)을 본다.

## 현재 구현 순서

현재 1차 MVP는 "추천 가능한 공고"를 만들기 위해 필요한 기준 데이터와 색인을 먼저 채우는 순서로 진행한다.

```text
MAT-7  업종 마스터 core
-> MAT-17 업종 공식 API 수집
-> MAT-21 업종 필터 조회 HTTP API
-> MAT-16 공고별 면허제한 수집/정규화
-> MAT-15 참가가능지역 수집/정규화
-> MAT-13 회사 기준 추천 후보 API
```

공고 목록/상세 조회는 이미 1차 뼈대가 있지만, 업종/면허 제한, 참가가능지역, 첨부파일, 자격조건 요약이 붙어야 서비스 화면의 정보 밀도가 충분해진다.

따라서 공고 수정, 삭제, 숨김, 복구 같은 운영 기능은 추천에 필요한 데이터 색인이 먼저 안정화된 뒤 별도 작업으로 다룬다.

## 문서 운영 원칙

- repo별 작업 규칙은 각 repo의 `AGENTS.md`에 둔다.
- 공유 지식은 이 저장소의 `llms.md`에서 출발한다.
- 현재 작업 상태와 다음 액션은 Linear로 관리한다.
- 완료된 세부 실행 기록은 wiki에 장기 보존하지 않는다.

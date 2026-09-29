# Mate 설계 결정

이 폴더에는 나중에도 다시 물어볼 가능성이 큰 설계 결정을 남긴다. 단순히 현재 코드가 어떻게 생겼는지를 나열하는 문서가 아니라, **어떤 문제가 있었고 왜 지금 방식을 선택했는지**를 설명하는 기록이다.

## ADR이란

ADR(Architecture Decision Record)은 시스템에 오래 영향을 주는 선택 하나를 짧게 기록한 문서다. 예를 들어 “Airflow를 쓴다”만 적는 것이 아니라 다음 내용을 함께 남긴다.

1. 당시 해결해야 했던 문제
2. 검토한 선택지와 포기한 이유
3. 최종 결정과 책임 경계
4. 이 결정으로 얻는 이점과 감수하는 제약
5. 현재도 그 결정이 적용되는지 확인할 근거

ADR은 작업 현황판이 아니다. 진행 상태와 다음 구현 순서는 Linear에서 관리하고, 실제 동작은 소유 저장소의 코드와 테스트가 기준이다.

## 읽는 방법

- 시스템 전체 맥락이 필요하면 먼저 [시스템 전체 구조](../overview/system-overview.md)를 읽는다.
- 낯선 용어는 [Mate 핵심 용어집](../overview/terminology.md)에서 확인한다.
- 특정 결정의 배경이 궁금할 때만 해당 ADR을 읽는다.
- 문서와 코드가 다르면 현재 코드를 확인하고, 문서 불일치를 별도 문제로 다룬다.

## 결정 목록

### 수집과 데이터 처리

- [ADR-0001 Airflow를 수집 경로로 사용](ADR-0001-use-airflow-for-collection.md)
- [ADR-0003 Source Payload 부분 성공 처리](ADR-0003-source-payload-partial-success.md)
- [ADR-0004 Source Payload 상태 언어](ADR-0004-source-payload-status-language.md)
- [ADR-0005 Window 기반 보강 수집과 Collection Run 사용](ADR-0005-window-collection-run-pattern.md)
- [ADR-0006 Backend 소유 비동기 Source Payload 처리](ADR-0006-backend-owned-async-source-payload-processing.md)

### Backend 데이터와 공고 조회

- [ADR-0002 JPA 대신 jOOQ 사용](ADR-0002-use-jooq-instead-of-jpa.md)
- [ADR-0007 A값 구성항목 관리](ADR-0007-a-value-component-governance.md)
- [ADR-0013 입찰분류 행의 조회 식별자와 페이지네이션](ADR-0013-classification-row-query-identity-and-pagination.md)
- [ADR-0014 회사 정보와 개인 공고 필터 분리](ADR-0014-separate-personal-bid-filter-from-company-profile.md)

### 로그인, 회사와 권한

- [ADR-0009 Google OAuth와 Mate 브라우저 세션](ADR-0009-google-oauth-only-browser-session.md) — 세션 완료 방식은 ADR-0015로 대체
- [ADR-0015 로그인 시도에 연결한 프론트 복귀와 세션 완료](ADR-0015-oauth-attempt-bound-session-completion.md)
- [ADR-0010 인증·미인증 회사 등록](ADR-0010-verified-and-unverified-company-registration.md)
- [ADR-0011 회사 권한·직급과 관리자 불변조건](ADR-0011-company-permissions-positions-and-admin-invariant.md)
- [ADR-0012 회사 병합과 분쟁 수명주기](ADR-0012-company-merge-and-dispute-lifecycle.md)

### AI와 파일 경계

- [ADR-0008 무상태 AI 서비스와 비공개 파일 접근](ADR-0008-separate-stateless-ai-service-and-private-object-access.md)

## 새 ADR을 쓰는 기준

다음 조건 중 하나라도 만족하면 ADR 후보가 된다.

- 여러 저장소의 책임 경계를 바꾼다.
- 데이터 의미나 되돌리기 어려운 저장 방식을 정한다.
- 보안·인증·권한의 기본 규칙을 정한다.
- 운영 복구 방식이나 장애 격리 방식에 오래 영향을 준다.
- 대안이 여럿이고, 미래의 사람이 선택 이유를 코드만 보고 알기 어렵다.

반대로 한 기능의 구현 순서, 파일 이름, 테스트 진행률, 임시 우회 방법은 ADR에 남기지 않는다.

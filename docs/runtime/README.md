# 실행 중인 Mate 이해하기

이 폴더는 Mate가 실제로 실행될 때 여러 저장소가 어떤 순서로 협력하고, 실패했을 때 어떤 상태를 남기며, 언제 작업을 끝났다고 판단하는지 설명한다.

도메인 문서가 “공고, 회사, 권한 같은 업무 개념이 무엇인가”를 설명한다면 Runtime 문서는 “그 개념이 실제 프로세스와 데이터베이스에서 어떻게 움직이는가”를 설명한다.

## 나라장터 수집부터 읽는 순서

1. [나라장터 수집 Runtime 개요](collection/overview.md) — Airflow와 Backend가 나누어 맡는 전체 실행 흐름
2. [Source payload 처리](collection/source-payload-processing.md) — 외부 API 원문을 안전하게 접수하고 업무 데이터로 바꾸는 방법
3. [Source payload 복구와 readiness](collection/recovery-and-readiness.md) — 서버 종료·일시 장애 뒤 복구와 완료 판단
4. [공고 보강 수집 operation](collection/enrichment-operations.md) — 업종·지역·기초금액·구매품목의 서로 다른 완료 조건
5. [개찰·낙찰 결과 수집](collection/bid-results.md) — 개찰 요약부터 최종 낙찰까지의 단계별 수집
6. [지역 기준정보 운영](reference-data/regions.md) — 외부 공식 자료에서 Backend 지역 마스터와 검색 매핑 후보까지

## Backend 배포와 수집 정지

- [중단이 필요한 Backend 배포](deployment/backend-maintenance.md) — 정책·도구가 설치된 환경의 일반 배포와 중단 필요 배포 선택, 수집 정지·서버 교체·복원 순서와 실패 경계

## 로그인과 회사 등록

- [Google 브라우저 로그인 Runtime](auth/google-browser-login.md) — 브라우저 redirect부터 Google 검증, 가입 또는 session 교환까지
- [회사 등록 검증 Runtime](verification/company-registration.md) — 비공개 문서 업로드, OCR, 국세청 확인과 최종 회사 등록까지

## 문서를 읽을 때 구분할 세 가지

### HTTP 요청이 성공했다

호출한 쪽의 데이터를 받은 쪽이 접수했다는 뜻이다. 비동기 처리가 끝났거나 사용자에게 보일 데이터가 갱신됐다는 뜻은 아니다.

### 처리 작업이 끝났다

Backend가 원문을 읽어 정상 결과, 실패한 항목, 의도적으로 제외한 항목으로 분류하고 작업 상태를 최종 확정했다는 뜻이다.

### 수집 operation이 끝났다

해당 실행에 필요한 모든 페이지와 대상이 설명됐고, Backend가 전체 결과와 실패 근거를 다시 검산해 업무 단위의 최종 상태를 정했다는 뜻이다.

이 세 시점을 하나로 생각하면 “API는 성공했는데 왜 화면 값이 아직 안 바뀌었는가”, “처리는 끝났는데 왜 operation은 실패인가” 같은 상황을 이해하기 어렵다. 각 상세 문서는 이 경계를 공통 기준으로 사용한다.

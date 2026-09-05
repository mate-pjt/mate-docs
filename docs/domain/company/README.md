# 회사 도메인 문서 안내

회사를 처음 이해할 때는 "어떤 정보를 보여 주는가"와 "왜 인증 회사라고 부를 수 있는가"를 먼저 분리한다. 공개 데이터가 풍부한 회사도 공식 문서 인증을 거치지 않았다면 미인증일 수 있고, 인증 회사도 모든 면허와 실적이 자동으로 최신이라는 뜻은 아니다.

## 읽는 순서

1. [회사 개요와 프로필](overview-and-profile.md) — 회사 identity, 기본정보, 업종, 시공능력, 공공인증과 공사실적이 어떤 출처에서 보강되는지
2. [회사 등록과 검증](registration-and-verification.md) — 사업자번호 미인증 등록과 사업자등록증명 인증 등록이 갈라지는 이유와 사용자 분기
3. [회사 소속과 직급](membership-and-positions.md) — 기존 회사 합류 신청, 직원 초대와 회사별 공용 직급
4. [회사 권한](permissions.md) — leaf 권한, 화면 category, preset과 실제 표시 role의 차이
5. [회사 합치기와 분쟁](merge-and-dispute.md) — 같은 사업자번호의 인증·미인증 회사 충돌을 검토하고 정리하는 흐름
6. [회사 등록 검증 Runtime](../../runtime/verification/company-registration.md) — 브라우저, Backend, 비공개 객체 저장소와 무상태 Mate AI가 실제로 협력하고 실패를 복구하는 방법

선택의 배경은 [ADR-0010 인증 회사와 미인증 회사 등록을 분리](../../decisions/ADR-0010-verified-and-unverified-company-registration.md), [ADR-0011 회사 권한·직급과 관리자 불변식](../../decisions/ADR-0011-company-permissions-positions-and-admin-invariant.md), [ADR-0012 회사 합치기와 분쟁 수명주기](../../decisions/ADR-0012-company-merge-and-dispute-lifecycle.md)에서 확인한다. AI 서비스와 파일 접근의 경계는 [ADR-0008 무상태 AI 서비스 분리와 비공개 객체 접근](../../decisions/ADR-0008-separate-stateless-ai-service-and-private-object-access.md)에서 설명한다.

## 먼저 기억할 세 문장

- 사업자번호와 공개 정보만으로도 회사를 만들 수 있지만 그 회사는 `UNVERIFIED`다.
- 현재 자동 인증에 허용하는 문서는 최근 30일 이내 발급된 **사업자등록증명**뿐이며, 최초 교부 문서인 **사업자등록증**은 허용하지 않는다.
- OCR은 문서 종류와 글자를 추출할 뿐이다. 인증은 Backend가 발급일, 국세청 진위와 사업 상태, 사용자 최종 확인을 연결해 확정한다.

시스템 전체에서 쓰는 말과 저장소 책임이 낯설다면 [Mate 핵심 용어집](../../overview/terminology.md)과 [Mate 시스템 개요](../../overview/system-overview.md)를 먼저 읽는다.

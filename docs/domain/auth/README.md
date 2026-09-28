# 인증 도메인 문서 안내

Mate를 처음 보는 사람이라면 인증을 “Google 버튼을 누르면 token을 받는 기능”으로만 생각하기 쉽다. 실제로는 서로 다른 세 가지 질문을 나눠야 한다.

1. Google에서 돌아온 사람이 이전에 가입한 사람과 같은가?
2. 아직 가입하지 않았다면 어떤 정보와 동의를 받아 Mate Account를 만드는가?
3. 가입 또는 로그인 뒤 브라우저가 Mate API를 안전하게 계속 호출하도록 어떻게 세션을 유지하는가?

첫 번째와 두 번째는 도메인 문서, 세 번째와 브라우저 redirect 왕복은 runtime 문서에서 설명한다.

## 먼저 읽을 문서

1. [Account와 Google 소셜 identity](account-and-social-identity.md) — Google `sub`, 연락용 이메일, 가입·로그인·계정 확인을 서로 구분하는 이유
2. [Google 브라우저 로그인 Runtime](../../runtime/auth/google-browser-login.md) — redirect, callback, `state`·`nonce`·PKCE, 시도별 쿠키·프론트 복귀·로그인 완료, access·refresh session의 전체 실행 순서
3. [ADR-0009 Google OAuth만 사용하는 브라우저 세션](../../decisions/ADR-0009-google-oauth-only-browser-session.md) — Google과 Mate 세션을 구분한 최초 결정 근거
4. [ADR-0015 로그인 시도에 연결한 프론트 복귀와 세션 완료](../../decisions/ADR-0015-oauth-attempt-bound-session-completion.md) — 여러 프론트의 복귀, 같은 시도 쿠키와 세션 발급 시점의 결정

## 한눈에 보는 경계

```text
Google 인증
-> Google이 보장한 subject와 이번 인증 결과를 확인
-> Mate가 기존 social identity 또는 신규 가입 후보를 판정
-> Mate Account와 브라우저 session을 생성하거나 확인
-> Mate access token으로 Mate API 호출
```

- Google은 사용자가 Google 계정을 통제하는지 확인한다.
- Mate Backend는 Google 결과를 검증하고 `Google + sub`를 Mate Account에 연결한다.
- Mate Account의 상태, 약관 동의, 회사 소속과 권한은 Google이 아니라 Mate가 관리한다.
- 브라우저는 redirect와 cookie를 운반하고, Mate Web은 callback 완료와 세션 갱신 순서를 조율한다.

사용자 소셜 인증 제공자는 Google 하나다. 로그인·가입의 identity는 Google이 검증한 provider subject를 기준으로 한다.

## 문서를 읽을 때 혼동하지 않을 값

| 값 | 답하는 질문 | 답하지 않는 질문 |
| --- | --- | --- |
| Google `sub` | 같은 Google identity인가? | 지금 연락할 이메일이 무엇인가? |
| Google 확인 이메일 | Google이 이번 또는 최근 인증에서 확인한 이메일인가? | 그 이메일 문자열만으로 같은 Mate Account인가? |
| Mate Account 이메일 | Mate가 보존한 연락용 profile 값은 무엇인가? | 로그인 identity가 무엇인가? |
| Mate Account ID | Mate 안의 같은 사용자인가? | Google 계정 자체의 상태가 무엇인가? |
| login session ID | 현재 브라우저 로그인 상태가 어느 서버 세션에 묶였는가? | 사용자의 장기 identity가 무엇인가? |

이 값들을 하나의 “사용자 이메일”로 합치면 Google 이메일 변경, 같은 이메일 문자열을 가진 별도 identity, 새 로그인에 의한 이전 세션 교체를 올바르게 설명할 수 없다.

## 현재 문서의 근거와 한계

정확한 계약은 `mate-backend`의 코드·테스트·설정과 `mate-web-reference`의 참고 클라이언트에서 확인한다. 실제 배포 환경의 Google Console 설정, 환경변수, cookie 전송 여부, 운영 DB 상태와 사용 브라우저의 Web Locks 지원 여부는 저장소만으로 확인하지 않았다.

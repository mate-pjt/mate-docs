# ADR-0009 Google OAuth만 사용하는 브라우저 세션

## 상태

Accepted

## 맥락과 문제

Mate의 로그인은 외부 인증 제공자에게 사용자 인증을 맡기되, Mate 안의 계정과 회사 권한은 Mate가 관리해야 한다. 이때 브라우저 redirect를 거치는 값, Google이 발급한 token, Mate의 장기 세션 credential이 섞이면 다음 문제가 생긴다.

- callback URL이나 브라우저 저장소에 token이 남을 수 있다.
- 로그인 시작 요청과 callback을 다른 브라우저가 가로챌 수 있다.
- authorization code나 ID token이 다른 로그인 시도에 재사용될 수 있다.
- Google 이메일 변경이 Mate 계정 식별을 흔들 수 있다.
- callback 직후의 cookie 변경과 일반 refresh가 여러 탭에서 경쟁할 수 있다.

현재 제품에서 동작하는 소셜 인증 제공자는 Google뿐이다. 참고 화면에 Naver 버튼이 보이더라도 비활성 안내이며, Naver 로그인이 구현됐다는 뜻이 아니다.

## 용어

- **OAuth authorization 거래**는 Google로 이동하기 전에 만들고 callback을 한 번 연결하는 제한 시간 상태다.
- **provider identity**는 외부 제공자와 그 제공자가 계정마다 발급한 변경되지 않는 `subject`의 조합이다. Mate 로그인 식별자는 이메일이 아니라 `Google + subject`다.
- **state**는 시작한 OAuth 거래와 callback을 맞추는 일회용 비밀값이다.
- **nonce**는 Google ID token이 이번 로그인 요청에서 발급됐는지 확인하는 일회용 값이다.
- **PKCE**는 authorization code를 가로챈 쪽이 code verifier 없이 token으로 교환하지 못하게 하는 증명 절차다.
- **completion 교환**은 callback이 만든 짧은 수명의 완료 credential을 표준 브라우저 세션과 access token 응답으로 승격하는 handoff다.
- **access token**은 API 요청에 사용하는 짧은 수명의 token이고, **refresh session**은 새 access token을 발급하기 위해 서버가 추적하는 더 긴 수명의 로그인 상태다.

## 검토한 대안

### Google과 Naver를 동시에 지원한다

사용자 선택은 넓어지지만, 제공자마다 claim 검증, 장애 처리, 계정 연결과 탈취 방어를 별도로 검증해야 한다. 현재 Naver backend 계약과 동작 테스트가 없으므로 지원하는 것처럼 표시하지 않는다.

### 이메일로 기존 Mate 계정을 찾는다

화면에서 이해하기 쉽지만 이메일은 바뀔 수 있고, 같은 이메일 문자열이 provider identity와 같은 신원이라는 보장도 없다. 확인 이메일은 가입 조건과 최근 확인 정보로만 사용하고 로그인 key로 사용하지 않는다.

### callback에서 곧바로 access token과 refresh token을 URL에 넣는다

구현은 단순하지만 브라우저 기록, referrer, 로그와 화면 분석 도구로 credential이 노출될 수 있다. redirect에는 고정된 내부 경로와 제한된 상태만 사용한다.

### callback이 일반 refresh API를 호출하게 한다

OAuth 완료 cookie와 이미 존재하는 refresh cookie가 동시에 해석되고, callback bootstrap과 일반 페이지 bootstrap이 경쟁할 수 있다. callback 전용 completion 교환을 둔다.

## 결정

### 도메인 정책

Mate의 사용자 소셜 로그인 제공자는 Google 하나로 제한한다. 제공자 추가는 UI 버튼을 켜는 변경이 아니라, 별도 identity·claim 검증·계정 연결·장애 계약을 갖춘 새 결정으로 다룬다.

로그인 흐름은 다음과 같다.

```text
브라우저 -> Mate authorization 시작 -> Google 이동
Google -> Mate callback -> 기존 계정 또는 신규 가입 후보 판정
기존 계정 -> Mate Web callback -> completion 교환 -> 로그인 세션
신규 subject -> Mate 가입 화면 -> 약관·프로필 확정 -> 로그인 세션
```

OAuth 거래는 `state`, 별도 브라우저 binding, `nonce`, PKCE를 서로 다른 목적으로 모두 사용한다.

- `state` digest와 브라우저 binding digest가 모두 맞는 거래만 callback에서 한 번 claim한다.
- Google ID token의 서명, issuer, audience, 만료와 `nonce`를 검증한다.
- authorization code는 저장해 둔 PKCE verifier로만 교환한다.
- 기존 계정은 `Google + subject`로 찾는다. 이메일 일치만으로 계정을 연결하지 않는다.
- 신규 가입에는 Google이 확인했다고 명시한 이메일이 필요하지만, 그 이메일 자체가 provider identity는 아니다.

기존 계정 callback은 access token을 redirect URL에 싣지 않는다. Backend는 짧은 수명의 HttpOnly completion cookie를 만들고 고정된 Web callback으로 보낸다. Web은 completion API를 한 번 시작해 다음 결과로 교환한다.

- 표준 경로의 HttpOnly refresh cookie
- 응답 body의 짧은 access token
- 현재 계정과 활성 회사 소속 요약

Web은 access token을 메모리에만 보관한다. refresh credential은 서버에서 digest로 저장하고 refresh 때 회전하며, logout·만료·새 로그인 교체를 서버 상태로 추적한다.

여기서 "한 번 교환"은 callback 화면이 completion handoff를 한 번 시작하고 전용 cookie를 지운다는 브라우저 계약이다. 네트워크 응답을 잃은 경우까지 새 로그인을 강제하지 않도록, 현재 Backend는 같은 초기 credential의 제한 시간 내 재요청을 세션 회전 없이 멱등하게 처리한다. 재요청은 두 번째 로그인 세션을 만드는 동작이 아니다.

### 지원하는 동작과 제약

Backend의 provider enum과 OAuth endpoint는 Google만 제공한다. 공식 Google authorization, token, JWKS endpoint를 사용하고, callback 거래 claim 전에 외부 I/O를 시작하지 않는다.

현재 기본 설정에서 refresh session은 7일, OAuth completion handoff는 로그인 세션 생성 후 5분 이내다. 이 수명은 운영 설정값이지 provider identity의 도메인 의미는 아니다.

Web 참고 구현은 callback과 가입 route에서 일반 refresh bootstrap을 건너뛴다. completion·refresh·logout·가입 완료처럼 같은 cookie를 바꾸는 요청은 가능한 브라우저에서 동일 origin Web Lock으로 직렬화한다. Web Locks를 지원하지 않는 브라우저에서는 한 탭 안의 순서만 보장하며, 탭 간 직렬화까지 보장한다고 주장하지 않는다.

Naver 버튼은 비활성 "준비 중" 표시다. 현재 코드와 테스트는 Naver 인증 성공 경로를 제공하지 않는다.

## 결과와 trade-off

좋아지는 점:

- provider token과 Mate token이 redirect URL이나 영구 브라우저 저장소에 남지 않는다.
- 로그인 왕복, ID token, authorization code 탈취 방어가 서로 독립된 값으로 검증된다.
- Google 이메일 변경과 무관하게 같은 provider subject를 같은 identity로 추적한다.
- callback 전용 handoff와 일반 refresh의 책임이 분리된다.
- 서버가 refresh 회전, logout과 새 로그인에 의한 이전 세션 폐기를 감사할 수 있다.

감수하는 점:

- authorization 거래, 가입 거래, completion cookie와 refresh session처럼 제한 시간 상태가 여러 개 생긴다.
- 브라우저 cookie 정책, exact Origin, CORS와 여러 탭의 경쟁을 함께 테스트해야 한다.
- 제공자 장애가 로그인 시작과 callback에 직접 영향을 준다.
- Google 외 제공자를 추가하려면 같은 수준의 검증과 계정 연결 정책을 다시 설계해야 한다.

## 근거

- [Backend Google 인증 구현과 테스트](https://github.com/mate-pjt/mate-backend/pull/63)는 `state`·브라우저 binding·`nonce`·PKCE, provider subject, callback completion과 browser session을 함께 도입했다.
- [Web Google 인증 참고 구현과 테스트](https://github.com/mate-pjt/mate-web-reference/pull/1)는 전체 페이지 redirect, callback 전용 completion, 메모리 access token과 비활성 Naver 표시를 연결했다.
- 현재 Backend의 `SocialAuthProvider`는 `GOOGLE`만 가지며, Web의 `GoogleAuthPanel`은 Naver 버튼을 disabled 상태로 렌더링한다.
- 현재 completion transaction 테스트는 동일 초기 credential 재요청이 세션을 회전하지 않는 멱등 동작임을 확인한다.

## 관련 문서

- [Mate 시스템 개요](../overview/system-overview.md)
- [Mate 핵심 용어](../overview/terminology.md)

# Google 브라우저 로그인 Runtime

> 이 문서는 브라우저가 Mate에서 Google 인증을 시작해 기존 Account 로그인 또는 신규 가입을 완료하고, 이후 access·refresh session을 유지하는 현재 실행 계약을 설명한다. identity와 이메일의 업무 의미는 [Account와 Google 소셜 identity](../../domain/auth/account-and-social-identity.md)를 먼저 본다.

## 1. 왜 redirect 뒤에 한 단계가 더 필요한가

Google 로그인은 Backend 내부 함수 호출이 아니라 브라우저가 Mate와 Google 사이를 왕복하는 과정이다. 왕복 중에는 서로 다른 위험이 있다.

- callback이 Mate가 시작한 요청인지 확인해야 한다.
- 로그인 시작 브라우저와 callback 브라우저가 같은지 확인해야 한다.
- Google의 ID token이 이번 요청을 위해 발급됐는지 확인해야 한다.
- authorization code를 가로챈 쪽이 token으로 교환하지 못하게 해야 한다.
- callback URL에 Mate access·refresh credential을 넣지 않아야 한다.
- callback 직후 세션 생성과 일반 화면의 refresh가 서로 cookie를 덮어쓰지 않아야 한다.

그래서 한 개의 만능 token을 쓰지 않는다. `state`, 브라우저 binding, `nonce`, PKCE, callback handoff, access token과 refresh session이 각각 한 가지 책임을 맡는다.

## 2. 먼저 이해할 용어

| 용어 | 쉬운 뜻 | 막으려는 문제 |
| --- | --- | --- |
| OAuth authorization 거래 | Google로 떠나기 전 Backend가 만드는 5분짜리 로그인 시도 상태 | 오래됐거나 이미 처리한 callback 재사용 |
| `state` | 시작 거래를 callback과 맞추는 브라우저를 거치는 일회용 값 | 공격자가 만든 callback을 정상 로그인에 섞는 일 |
| 브라우저 binding | 시작할 때 HttpOnly cookie로 준 별도 일회용 값 | `state`만 얻은 다른 브라우저가 callback을 claim하는 일 |
| `nonce` | 이번 요청의 ID token인지 확인하는 값 | 다른 로그인에서 나온 ID token 재사용 |
| PKCE verifier·challenge | verifier 원문을 가진 Backend만 code를 교환할 수 있게 하는 한 쌍 | authorization code 탈취 |
| one-time handoff ticket | callback에서 만든 session을 Web callback 화면이 표준 browser session으로 넘겨받는 짧은 credential | Mate credential을 redirect URL에 노출하거나 일반 refresh와 섞는 일 |
| access token | API 요청의 `Authorization: Bearer`에 쓰는 30분 JWT | 매 요청에 refresh credential을 보내는 일 |
| refresh session | DB가 추적하는 7일짜리 WEB 로그인 상태 | access token 만료 뒤 재발급, 로그아웃과 새 로그인 교체 추적 |

현재 기본 설정의 수명은 OAuth 거래 5분, 신규 가입 거래 15분, callback handoff 5분, access token 30분, refresh session 7일이다. 모두 committed `main` 설정값이며 실제 배포 override 여부는 확인하지 않았다.

## 3. 전체 sequence

```mermaid
sequenceDiagram
    autonumber
    actor U as 사용자
    participant W as 브라우저와 Mate Web
    participant B as Mate Backend
    participant D as Mate DB
    participant G as Google

    U->>W: Google로 계속하기
    W->>B: GET /oauth/google/authorizations?returnTo=내부경로
    B->>D: PENDING 거래 저장<br/>state·binding·nonce digest, 암호화 PKCE verifier
    B-->>W: attempt HttpOnly cookie + 302 Google
    W->>G: authorization 요청<br/>state, nonce, PKCE challenge
    G-->>W: 302 Mate callback<br/>code, state 또는 error
    W->>B: GET /oauth/google/callback<br/>code, state + attempt cookie
    B->>D: state·binding·만료 확인 후 한 번 claim<br/>PKCE 암호문 제거
    B->>G: code + PKCE verifier로 token 교환
    G-->>B: ID token
    B->>B: JWKS 서명, issuer, audience,<br/>만료, azp, nonce 검증
    B->>D: GOOGLE + sub로 identity 조회

    alt 기존 identity와 활성 Account
        B->>D: 기존 WEB session 교체, 새 session 저장<br/>identity 최근 인증값 갱신
        B-->>W: completion HttpOnly cookie + 302 /auth/callback
        W->>B: POST /oauth/google/session-completions<br/>exact Origin + completion cookie
        B->>D: 생성 후 5분·session digest·Account 확인
        B-->>W: refresh HttpOnly cookie<br/>access token + Account·회사 문맥
        W->>W: access token을 메모리에 보관하고 returnTo로 이동
    else 처음 보는 sub
        B->>D: 15분짜리 가입 거래 저장<br/>ticket digest + 확인 이메일·profile snapshot
        B-->>W: signup HttpOnly cookie + 302 /auth/signup
        W->>B: GET /social-signups/current
        B-->>W: 확인 이메일·제안 profile·현재 필수 약관
        U->>W: profile 입력과 필수 약관 동의
        W->>B: POST /social-signups + signup cookie
        B->>D: Account·identity·동의·WEB session 생성<br/>가입 ticket 소비
        B-->>W: refresh HttpOnly cookie<br/>access token + 신규 Account 문맥
        W->>W: access token을 메모리에 보관
    end

    W->>B: 보호 API + Bearer access token
    B->>D: JWT의 session과 Account 현재 상태 확인
    B-->>W: 업무 응답
```

그림의 `/oauth/...`는 읽기 편하게 줄인 경로다. 실제 인증 endpoint는 모두 `/api/v1/auth` 아래에 있다.

## 4. 정상 흐름을 단계별로 읽기

### 4.1 시작: 내부 복귀 경로와 네 가지 방어값

Web은 브라우저 전체 페이지 이동으로 `GET /api/v1/auth/oauth/google/authorizations`를 호출한다. Backend는 `returnTo`가 `/`로 시작하는 내부 상대 경로인지 확인하고, 외부 URL·`//`·역슬래시·제어문자 등이 있으면 기본 `/bids`로 바꾼다.

Backend는 `state`, 브라우저 binding, `nonce`, PKCE verifier·challenge를 만든다.

- DB에는 `state`, binding, `nonce`의 원문이 아니라 digest를 저장한다.
- PKCE verifier는 callback code 교환에 필요하므로 runtime key로 암호화해 잠시 저장한다.
- 브라우저에는 binding 원문을 `mate_oauth_attempt` HttpOnly cookie로 보낸다.
- Google에는 `state`, `nonce`, S256 PKCE challenge와 `openid profile email` scope를 보낸다.

시작 endpoint는 attempt cookie를 설정하고 Google 공식 authorization endpoint로 302 redirect한다.

### 4.2 callback claim: Google 호출보다 먼저 한 번만 소비

Google은 성공하면 authorization `code`와 `state`, 사용자가 거부하면 `error`를 Mate callback으로 보낸다.

Backend는 외부 Google token endpoint를 호출하기 전에 먼저 DB 거래를 잠가 다음을 확인한다.

1. `state` digest로 찾은 거래가 Google용 `PENDING` 상태인가?
2. 5분 만료 전인가?
3. attempt cookie의 binding digest가 저장값과 일치하는가?
4. 암호화된 PKCE verifier가 아직 있는가?

모두 맞으면 거래를 `CLAIMED`로 바꾸고 DB의 PKCE 암호문을 즉시 제거한다. 같은 `state`로 두 번째 callback이 와도 이미 `PENDING`이 아니므로 재사용할 수 없다.

provider 거부도 callback 거래를 먼저 claim한 다음 실패로 끝낸다. 이 순서 덕분에 거부 callback 자체도 다시 사용할 수 없다.

### 4.3 Google 결과 검증

Backend는 복호화한 PKCE verifier와 code를 Google 공식 token endpoint에 보낸다. 응답에서는 ID token만 읽는다.

ID token은 다음 조건을 모두 통과해야 한다.

- Google 공식 JWKS의 RS256 서명
- 허용된 Google issuer
- Mate Google client ID를 포함한 audience와 필요한 `azp`
- 만료 claim과 현재 시간 검증
- 시작 거래에서 만든 `nonce`의 digest 일치
- 비어 있지 않고 허용 길이인 `sub`

Google 이메일은 claim이 있고 `email_verified=true`일 때만 확인 이메일로 인정한다. 검증이 끝난 뒤에도 기존 Account를 찾는 key는 이메일이 아니라 `GOOGLE + sub`다.

### 4.4 기존 Account: one-time handoff ticket을 표준 session으로 교환

기존 identity라면 Backend는 Account가 활성인지 확인하고 새 WEB session을 만든다. 한 Account에는 미폐기 WEB session을 하나만 두므로 이전 session이 있으면 `REPLACED_BY_NEW_LOGIN`으로 폐기한다.

callback은 Mate access token이나 refresh credential을 URL에 넣지 않는다. 대신 다음을 수행한다.

1. 새 session의 refresh credential을 one-time handoff ticket 역할의 `mate_oauth_session_completion` HttpOnly cookie에 넣는다.
2. cookie path를 callback 완료 endpoint 하나로 제한한다.
3. attempt cookie를 지운다.
4. Web의 고정 `/auth/callback?returnTo=...` 경로로 302 redirect한다.

Web callback 화면은 일반 refresh bootstrap을 건너뛰고 `POST /api/v1/auth/oauth/google/session-completions`를 호출한다. Backend는 exact frontend Origin, refresh digest, Account 상태, session 절대 만료와 “session 생성 후 5분 이내”를 확인한다.

성공하면 completion cookie를 지우고 같은 원문 credential을 표준 `mate_refresh_token` cookie로 보낸다. 응답 body에는 access token, Account와 활성 회사 문맥을 담는다. 이 완료 호출은 refresh digest를 회전하거나 별도 session을 만들지 않는다.

#### “one-time handoff ticket”과 제한된 재요청

문서에서는 역할을 쉽게 설명하려고 one-time handoff ticket이라고 부르지만, 현재 구현이 별도 ticket 행과 별도 token을 만드는 것은 아니다. 새 session의 초기 refresh credential을 전용 path cookie에 잠시 담아 handoff에 사용한다.

브라우저 계약상 callback 화면이 한 번 완료를 시작하고 completion cookie를 지우므로 일회용 handoff다. 다만 네트워크 응답을 잃어 cookie 삭제를 받지 못한 경우까지 새 Google 로그인을 강제하지 않기 위해 Backend는 같은 초기 credential을 session 생성 후 5분 안에는 반복 검증할 수 있다.

반복 호출은 같은 session과 같은 refresh credential을 돌려주며 session을 회전하지 않는다. 5분이 지났거나 credential이 다르거나 session이 폐기되면 실패한다. 따라서 “무기한 재사용 가능한 ticket”도 아니고 “첫 HTTP 응답을 잃으면 반드시 실패하는 엄격한 단발 token”도 아니다.

기존 WEB session 교체와 새 session 생성은 Google callback transaction에서 이미 끝난다. 이후 handoff가 실패하거나 5분을 넘겨도 그 transaction을 되돌리지는 않는다. 브라우저에 표준 refresh cookie가 생기지 않았다면 Google 로그인을 다시 시작해야 하고, 새 로그인은 앞서 만들어졌지만 넘겨받지 못한 session을 다시 교체한다.

### 4.5 신규 Account: 가입 ticket으로 이어가기

처음 보는 `sub`에는 Google 확인 이메일이 있어야 한다. Backend는 15분짜리 가입 거래에 provider, `sub`, ticket digest, 확인 이메일, 안전하게 정규화한 이름·HTTPS profile image URL, 내부 `returnTo`를 저장한다.

ticket 원문은 `mate_social_signup` HttpOnly cookie에만 두고 가입 API path로 제한한다. Web은 현재 가입 거래와 필수 약관을 조회한 뒤 profile과 동의 내용을 제출한다.

가입 완료는 Account, social identity, 약관 동의, WEB session과 ticket 소비를 한 transaction으로 저장한다. 성공 응답은 callback completion을 거치지 않고 바로 표준 refresh cookie와 access token을 돌려준다.

### 4.6 이후 요청: access와 refresh의 역할 분리

access token은 30분짜리 Bearer JWT다. Web 참고 구현은 이를 React session 상태, 즉 메모리에만 둔다. 새로고침으로 메모리 값이 사라지면 표준 refresh endpoint로 다시 만든다.

refresh credential은 HttpOnly cookie이므로 Web JavaScript가 원문을 읽지 않고 브라우저가 인증 API에 보낸다. Backend DB에는 원문 대신 digest와 절대 만료를 저장한다.

`POST /api/v1/auth/token/refresh`는 다음을 수행한다.

- exact Origin 확인
- session, Account와 현재 refresh digest 확인
- 같은 session ID에서 refresh digest 회전
- 절대 만료는 연장하지 않고 새 access token 발급
- Account·회사 문맥 반환

로그아웃은 맞는 refresh credential이면 session을 폐기하고 cookie를 지운다. cookie가 없거나 형식이 틀리거나 session을 찾지 못해도 멱등 200으로 끝나지만, Origin이 틀리면 cookie를 변경하지 않고 거부한다.

## 5. 여러 탭, 재사용과 교체

### 여러 탭에서 동시에 로그인을 시작한다

`mate_oauth_attempt`는 같은 이름의 host-only cookie다. 같은 브라우저에서 새 authorization을 시작하면 이전 binding cookie를 덮어쓴다. 이때 이전 탭의 callback은 자기 `state` 거래를 찾더라도 현재 cookie binding이 맞지 않아 실패한다.

callback 응답은 성공·실패와 관계없이 공유 attempt cookie를 지운다. 따라서 마지막으로 시작한 탭의 callback이 먼저 도착하면 그 흐름은 성공할 수 있고 이전 흐름은 실패한다. 반대로 이전 탭의 불일치 callback이 먼저 도착해 cookie를 지우면 마지막 탭도 binding cookie가 없어 실패할 수 있다. 여러 탭에서 authorization을 동시에 시작해도 하나가 반드시 성공한다고 보장하지 않는다.

각 authorization 거래 자체도 DB에서 한 번만 claim된다. 같은 callback URL을 다시 열거나 새로고침해도 이미 처리한 거래를 재사용하지 못한다.

### callback 화면과 일반 화면이 동시에 session cookie를 바꾼다

Web 참고 구현은 callback과 가입 route에서 일반 refresh bootstrap을 생략한다. 또한 completion, refresh, logout, 가입 완료처럼 browser session cookie를 바꾸는 네 요청을 하나의 동일 origin Web Lock으로 직렬화한다.

Web Locks를 지원하면 같은 origin의 여러 탭이 같은 lock을 쓴다. 지원하지 않으면 현재 탭 안의 promise queue만 제공하며 탭 사이 직렬화는 보장하지 않는다.

이 구분이 중요한 이유는 refresh credential이 회전하기 때문이다. 같은 오래된 refresh credential이 회전 뒤 다시 제출되면 Backend는 mismatch로 session을 폐기한다. 브라우저 간 직렬화가 가능한 환경에서는 뒤 요청이 갱신된 cookie를 사용하도록 순서를 만든다.

같은 completion 화면을 여러 탭에서 연 경우에도 cookie는 공유된다. lock을 먼저 얻은 탭이 성공 응답으로 completion cookie를 지우고 표준 refresh cookie를 만들면, 뒤 탭은 completion credential이 없어 실패할 수 있다. 이 실패가 첫 탭이 만든 표준 session을 취소하지는 않는다. 같은 가입 화면을 여러 탭에서 제출하는 경우에도 먼저 소비된 signup ticket을 뒤 요청이 다시 소비할 수 없다.

### 새 로그인이 이전 로그인을 교체한다

같은 Account에 새 WEB session을 만들면 이전 미폐기 WEB session을 폐기하고 새 session ID를 기록한다. 이전 refresh 요청은 `SESSION_REPLACED`가 되고, 이전 access token도 매 보호 요청에서 session 상태를 다시 확인하므로 사용할 수 없다.

### 재사용별 결과

| 다시 사용한 값 | 현재 결과 |
| --- | --- |
| 이미 claim된 OAuth `state` | `PENDING`이 아니므로 callback 거부 |
| 다른 브라우저 binding과 OAuth `state` | digest 불일치로 callback 거부 |
| 사용자가 거부한 callback | 거래를 실패로 끝내 재사용 불가 |
| 같은 completion credential, 생성 후 5분 이내 | 같은 session으로 멱등 완료, refresh 회전 없음 |
| completion credential, 생성 후 5분 이후 | session invalid |
| 소비되거나 교체된 signup ticket | 가입 거래 invalid |
| 회전 전 refresh credential | digest mismatch로 현재 session 폐기 |
| 새 로그인으로 교체된 session credential | session replaced |
| logout을 다시 호출 | cookie 상태와 무관하게 멱등 성공 |

## 6. 만료와 실패 흐름

| 단계 | 실패 조건 예시 | 사용자·상태 결과 |
| --- | --- | --- |
| authorization claim | state·binding 누락/불일치, 이미 claim, 5분 만료 | Google 교환 없이 callback 실패 redirect |
| Google 승인 | 사용자가 거부 | 거래를 실패로 끝내고 승인 거부 오류 redirect |
| code 교환 | code 누락·재사용·Google 4xx | 요청 오류로 callback 실패 |
| provider 통신 | timeout, 429, Google 5xx | provider unavailable로 callback 실패 |
| ID token | 서명·issuer·audience·만료·`azp`·nonce·`sub` 오류 | ID token invalid로 callback 실패 |
| identity 판정 | 새 `sub`인데 확인 이메일 없음 | 신규 가입 불가 오류 redirect |
| 기존 Account | 비활성 또는 삭제 | 로그인 세션 완료 거부 |
| signup | 15분 만료, ticket 재사용, 약관 버전 변경, identity 경합 | cookie를 지우는 terminal 오류 또는 약관 불일치 |
| callback handoff | Origin 불일치 | 403; Origin 검증이 먼저 실패하므로 completion cookie를 변경하지 않음 |
| callback handoff | credential 불일치, session 폐기, 생성 후 5분 만료 | 401/403과 함께 completion cookie 삭제; 표준 session 응답 없음 |
| refresh | 7일 절대 만료 | session을 만료 사유로 폐기하고 cookie 삭제 대상 오류 |
| refresh | digest mismatch | 탈취·오래된 credential 가능성으로 session 폐기 |
| access API | JWT 오류, session 교체·폐기·만료, Account 비활성 | 보호 API 인증 실패 |

callback 실패 redirect에는 provider 내부 응답이나 비밀값을 싣지 않는다. 기존 로그인 callback 경로에는 안정된 공개 오류 code 하나만 전달한다. 성공 redirect도 access·refresh credential을 URL에 넣지 않고 내부 `returnTo`만 전달한다.

## 7. 저장 위치별 비밀값과 상태

### 브라우저에 두는 값

| 위치 | 원문 값 | 범위와 이유 |
| --- | --- | --- |
| Google/Mate callback URL | authorization `code`, `state` 또는 provider `error` | 외부 redirect protocol에 필요한 일시 값이다. Backend 처리 뒤 고정 Web 경로로 다시 redirect한다. |
| `mate_oauth_attempt` cookie | 브라우저 binding | HttpOnly, SameSite=Lax, Google OAuth API path 전용, 거래 만료까지만 유지 |
| `mate_social_signup` cookie | 가입 ticket | HttpOnly, SameSite=Lax, 가입 API path 전용, 가입 거래 만료까지만 유지 |
| `mate_oauth_session_completion` cookie | 새 session의 초기 refresh credential | HttpOnly, SameSite=Lax, completion endpoint 전용, 최대 5분 |
| `mate_refresh_token` cookie | 표준 refresh credential | HttpOnly, SameSite=Lax, `/api/v1/auth` path, session 절대 만료까지 |
| Web 메모리 | Mate access JWT와 인증 응답 | API 호출에 쓰며 localStorage·sessionStorage에 저장하는 코드는 현재 참고 구현에 없다. |

cookie는 host-only이며 현재 기본 설정은 `Secure=true`다. 실제 배포 응답에서 설정이 그대로 적용됐는지는 저장소만으로 확인하지 않았다.

Google callback의 `code`와 `state`가 브라우저 기록에 어떻게 남는지는 브라우저 동작과 배포 정책에 따라 달라 저장소만으로 확인할 수 없다. Backend가 보장하는 경계는 callback 처리 뒤 Mate credential이 없는 고정 Web URL로 즉시 다시 redirect한다는 것이다.

### DB에 두는 값

| 상태 | 저장하는 값 | 저장 이유 |
| --- | --- | --- |
| OAuth authorization 거래 | provider, state·binding·nonce digest, 암호화 PKCE verifier, 내부 return path, 상태와 시각 | callback을 정확히 한 번 claim하고 만료·완료·실패를 설명한다. PKCE 암호문은 claim과 동시에 제거한다. |
| 신규 가입 거래 | provider, `sub`, signup ticket digest, 확인 이메일, 제한된 profile snapshot, 내부 return path, 상태와 시각 | callback과 사용자 가입 확정을 제한 시간 동안 잇는다. 소비·실패 시 ticket digest를 제거한다. |
| social identity | Account ID, `GOOGLE + sub`, 최근 인증 시각, 최근 Google 확인 이메일과 시각 | 이메일과 무관한 기존 Account 판정 |
| WEB login session | session ID, Account ID, refresh digest, 절대 만료, 갱신·폐기·교체 이력 | refresh 회전, logout과 새 로그인 교체를 서버에서 판정 |

### 저장하지 않는 값

- OAuth `state`, browser binding, `nonce` 원문을 DB에 저장하지 않는다.
- PKCE verifier 평문을 저장하지 않는다. 암호문도 callback claim 뒤에는 DB에 남기지 않는다.
- Google authorization code를 DB에 저장하지 않는다.
- Google ID token, Google access token, Google refresh token을 저장하지 않는다. 현재 token 응답에서는 ID token만 읽어 검증한다.
- Mate refresh credential 원문을 DB에 저장하지 않는다.
- Mate access JWT 원문을 DB session에 저장하지 않는다.
- callback이나 Web redirect URL에 Mate access·refresh credential을 넣지 않는다.
- 현재 Web 참고 구현은 access token을 localStorage나 sessionStorage에 저장하지 않는다.

## 8. 브라우저·Backend·Google·DB 책임 경계

| 주체 | 맡는 책임 | 맡지 않는 책임 |
| --- | --- | --- |
| 브라우저 | redirect 수행, path에 맞는 HttpOnly cookie 전송, Origin 제공 | ID token 검증, Account 판정 |
| Mate Web | Google 시작 navigation, callback·가입 화면, access token 메모리 상태, cookie 변경 요청 직렬화 | HttpOnly credential 원문 해석, `sub`로 DB 조회 |
| Mate Backend | 방어값 생성·검증, Google code 교환·ID token 검증, identity·Account·session 판정, cookie와 공개 redirect 생성 | Google 사용자 인증 UI, 브라우저의 Web Locks 지원 보장 |
| Google | 사용자 인증·동의, code와 서명된 ID token 발급, 공식 JWKS 제공 | Mate Account·약관·회사 권한·session 관리 |
| Mate DB | 일회용 거래 상태, identity 연결, Account, 약관 동의, refresh session 이력과 digest 보존 | 브라우저 cookie 원문, access JWT 원문 보관 |

Backend는 cookie를 사용하는 completion·refresh·logout 요청에서 exact frontend Origin을 검증하고, credentials CORS도 한 개의 정확한 frontend origin만 허용한다. callback GET은 Google redirect를 받아야 하므로 같은 방식의 Web Origin POST가 아니라 `state`와 attempt cookie binding으로 왕복을 검증한다.

## 9. 현재 확인할 수 없는 운영 사실

- 실제 배포의 frontend origin, Google client ID·secret, callback URI와 OAuth encryption/JWT key 값
- Google Console에 등록된 redirect URI가 배포 설정과 일치하는지
- TLS 종료, reverse proxy와 브라우저에서 Secure cookie가 실제로 오가는지
- 운영 DB가 최신 migration까지 적용됐는지와 현재 session·identity 데이터
- 사용자의 브라우저가 Web Locks를 지원하는지, 지원하지 않을 때 여러 탭 경쟁이 실제로 얼마나 발생하는지
- provider 장애 시 운영 모니터링·알림과 고객지원 절차

이 항목들은 코드 계약에서 추정하지 않고 배포 환경과 운영 관측으로 별도 확인해야 한다.

## 관련 문서

- [인증 도메인 문서 안내](../../domain/auth/README.md)
- [Account와 Google 소셜 identity](../../domain/auth/account-and-social-identity.md)
- [Google OAuth 브라우저 세션 결정](../../decisions/ADR-0009-google-oauth-only-browser-session.md)

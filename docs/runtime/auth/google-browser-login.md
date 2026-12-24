# Google 브라우저 로그인 Runtime

> Google 로그인 버튼을 누른 화면으로 돌아와 로그인 또는 가입을 마치는 과정이다. Google의 사용자 인증과 Mate의 세션 발급은 서로 다른 시점에 일어난다. 계정 식별의 의미는 [Account와 Google 소셜 identity](../../domain/auth/account-and-social-identity.md), 선택 이유는 [시도에 연결한 로그인 완료 결정](../../decisions/ADR-0015-oauth-attempt-bound-session-completion.md)을 본다.

## 1. 어떤 화면에서 시작했는지 기억해야 한다

로컬 프론트와 개발 프론트가 같은 Backend를 사용할 수 있다. Google이 돌아오는 곳은 Backend의 고정 callback 주소지만, 사용자가 마지막으로 도착해야 할 화면은 로그인을 시작한 프론트다.

그래서 Backend는 로그인마다 **출발 프론트 주소, 로그인 시도 번호, 브라우저 확인값**을 연결한다. Google 인증이 끝나면 출발 프론트로 돌아가고, 그 프론트가 같은 시도의 완료 API를 호출해야 Mate 세션을 만든다.

| 값 | 의미와 저장 위치 |
| --- | --- |
| `returnOrigin` | 출발 프론트의 scheme·host·port. 시작 때 허용 목록과 정확히 비교하고 DB에 저장한다. 쿠키에 넣는 주소가 아니다. |
| `returnTo` | 로그인 후 그 프론트 안에서 이동할 내부 경로. 예: `/bids?view=recommended`. 프론트 주소와 별개다. |
| `flowId` | Backend가 UUID로 만든 로그인 시도의 DB ID. 비밀값이 아니라 어느 시도를 완료할지 고르는 번호다. |
| browser binding | Backend가 생성한 난수. 원문은 시도별 HttpOnly 쿠키에, 검증용 digest는 DB에 둔다. JWT나 refresh token이 아니다. |
| `state` | Google에 보냈다가 Backend callback으로 돌아오는 값. DB의 로그인 시도를 찾고 callback 재사용을 막는다. |
| `nonce` | Google ID token이 이번 요청에서 발급됐는지 확인하는 값이다. |
| PKCE verifier·challenge | Backend가 보관한 verifier로만 Google authorization code를 교환하게 하는 한 쌍이다. |
| access JWT·refresh credential | Mate 로그인이 확정된 뒤 API 호출과 세션 갱신에 쓰는 값이다. 로그인 시도 쿠키와 구별한다. |

쿠키 이름은 `mate_oauth_attempt_<flowId>`다. 이름에 시도 번호가 적혀 있다는 사실만 믿지 않고, 쿠키 값의 digest가 그 시도의 DB 기록과 같은지도 확인한다.

## 2. 브라우저 이동과 API 요청을 구분한다

로그인에는 callback이 두 개 있다.

- **Backend callback**: Google이 code와 state를 돌려주는 API다. 여기서 Backend가 Google과 통신하고 인증 결과를 검증한다.
- **Frontend callback**: 기존 회원에게 보이는 `/auth/callback` 화면이다. 이 화면의 JavaScript가 Mate 로그인 완료 API를 호출한다.

Google Console에 등록하는 redirect URI는 Backend callback이다. 출발 프론트마다 Google callback을 새로 등록하는 방식이 아니다. 신규 사용자는 Frontend callback 대신 `/auth/signup`으로 이동한다.

```mermaid
sequenceDiagram
    autonumber
    actor U as 사용자
    participant W as 브라우저와 프론트
    participant B as Mate Backend
    participant D as DB
    participant G as Google
    U->>W: Google 로그인 선택
    W->>B: 페이지 이동 GET authorizations (returnOrigin, returnTo)
    B->>D: 허용 주소와 시도별 검증 정보 저장
    B-->>W: 시도 쿠키 설정, 302 Google 주소
    W->>G: Google 인증 화면으로 이동
    G-->>W: 302 Backend callback (code, state)
    W->>B: callback GET와 시도 쿠키
    B->>D: state와 쿠키 검증, 시도 한 번 claim
    B->>G: code와 PKCE verifier로 token 교환
    G-->>B: ID token
    B->>B: 서명, issuer, audience, 만료, nonce 검증
    alt 기존 회원
        B->>D: 인증된 회원과 완료 기한 저장 (세션 발급 전)
        B-->>W: 같은 시도 쿠키 유지, 출발 프론트 callback으로 302
        W->>B: 완료 POST (flowId, Origin, 시도 쿠키)
        B->>D: 시도 검증, 일회 소비와 세션 발급을 함께 확정
    else 신규 사용자
        B->>D: 같은 flowId의 가입 후보 저장
        B-->>W: 같은 시도 쿠키 유지, 출발 프론트 signup으로 302
        W->>B: 가입 조회 GET (flowId, Origin, 시도 쿠키)
        B-->>W: 확인 이메일, 프로필 제안, 필수 약관
        U->>W: 프로필 입력과 약관 동의
        W->>B: 가입 POST (flowId, Origin, 시도 쿠키, 입력 정보)
        B->>D: 회원, identity, 동의, 세션, 시도 소비를 함께 확정
    end
    B-->>W: access 응답, refresh 쿠키, 사용한 시도 쿠키 삭제
    W->>W: access를 메모리에 보관하고 내부 경로로 이동
```

Google이 Backend 서버를 직접 호출하는 화살표가 아니다. Google의 redirect 응답을 받은 **브라우저가 Backend callback으로 이동**한다. 그다음 code 교환과 ID token 검증에 필요한 통신은 **Backend와 Google 사이**에서 이루어진다.

## 3. 시작부터 완료까지 실제 요청으로 읽기

### 3.1 프론트가 로그인 시작 주소로 이동한다

다음은 호출 순서를 보여 주는 예시다. Backend 주소는 각 실행 환경의 설정을 사용한다.

```javascript
const backendOrigin = "https://api.example.test"; // 예시 Backend 주소
const loginUrl = new URL(
  "/api/v1/auth/oauth/google/authorizations",
  backendOrigin,
);
loginUrl.searchParams.set("returnOrigin", window.location.origin);
loginUrl.searchParams.set("returnTo", "/bids?view=recommended");
window.location.assign(loginUrl.href);
```

이 호출은 JSON을 받는 `fetch`가 아니라 **현재 페이지를 이동하는 navigation**이다. Backend의 302 응답을 따라 브라우저가 Google 로그인 화면을 열어야 하기 때문이다. `fetch`로 redirect를 따라가더라도 현재 문서가 Google 화면으로 바뀌지는 않는다.

`returnOrigin`은 정확히 하나의 비어 있지 않은 값이어야 한다. navigation GET에 브라우저의 `Origin` 헤더가 항상 포함된다고 전제하지 않으므로 시작 프론트를 명시적으로 전달한다. Backend는 입력을 그대로 신뢰하지 않고 `allowedFrontendOrigins`와 정확히 비교한다. 입력 생략 시 기본 프론트로 보내는 호환 동작은 없다.

`returnTo`는 별도로 내부 상대 경로인지 검사한다. 외부 URL, `//`, 역슬래시나 제어문자 등 안전하지 않은 입력은 기본 내부 경로로 정규화한다. 내부 경로의 기본값과 복귀 프론트의 기본값은 다른 개념이다.

Backend는 시도 ID와 state·binding·nonce·PKCE를 생성하고, digest·암호화 verifier·복귀 주소를 같은 거래에 저장한다. binding 원문을 시도 쿠키로 설정하고 Google authorization 주소로 302 응답한다.

### 3.2 Backend callback이 Google 인증 결과를 확인한다

Backend는 외부 Google 호출 전에 `state`로 거래를 찾고, 그 거래 ID에 해당하는 쿠키를 선택한다. PENDING 상태, 만료 전, binding digest 일치와 PKCE verifier 존재를 확인한 뒤 CLAIMED로 바꾼다. PKCE 암호문은 claim과 함께 DB에서 제거한다. 같은 callback은 다시 claim할 수 없다.

저장한 `returnOrigin`도 현재 허용 목록으로 다시 검사한다. 사용자가 Google 화면에 있는 사이 설정이 바뀌었더라도 지금 허용하지 않는 주소로 보내지 않기 위해서다.

그다음 Backend가 code와 복호화한 PKCE verifier로 Google token endpoint를 호출한다. ID token의 Google 서명, issuer, audience·필요한 azp, 만료, nonce와 sub를 검증한다. 기존 회원은 이메일이 아니라 `GOOGLE + sub`로 찾는다. 신규 가입에는 Google이 확인한 이메일이 필요하다.

### 3.3 기존 회원은 인증 결과만 저장하고 프론트로 보낸다

활성 회원이면 OAuth 거래에 인증된 Account ID와 로그인 완료 기한을 저장한다. **이때 access·refresh를 발급하거나 기존 WEB 세션을 교체하지 않는다.**

Backend는 기존 시도 쿠키의 같은 binding을 완료 기한까지 유지하도록 다시 설정하고, 저장한 프론트의 다음 주소로 보낸다.

```text
<returnOrigin>/auth/callback?returnTo=<인코딩된 내부 경로>&flowId=<시도 UUID>
```

별도의 완료 쿠키는 없다. URL의 flowId는 조회할 시도를 선택할 뿐이며 access·refresh credential은 URL에 넣지 않는다.

### 3.4 프론트 callback 화면이 로그인 완료를 요청한다

프론트는 URL의 flowId가 정확히 하나인지 확인한 뒤 다음 요청을 시작한다. 아래 코드는 요청 형태의 예시이며 실제 클라이언트는 실패 응답 처리와 중복 호출 방지까지 담당한다.

```javascript
const values = new URLSearchParams(window.location.search).getAll("flowId");
if (values.length !== 1 || !values[0]) throw new Error("로그인을 다시 시작하세요.");
const query = new URLSearchParams({ flowId: values[0] });
const response = await fetch(
  `${backendOrigin}/api/v1/auth/oauth/google/session-completions?${query}`,
  { method: "POST", credentials: "include", cache: "no-store" },
);
```

Backend에는 소문자 표준 UUID 하나가 필요하다. Origin은 브라우저가 보내며 프론트 코드가 임의 헤더로 설정하지 않는다. 브라우저는 전송 조건에 맞는 시도 쿠키를 자동으로 보낸다.

Backend는 다음을 함께 검사한다.

1. 요청 Origin이 현재 허용 목록에 있고, 해당 시도에 저장한 returnOrigin과 같은가?
2. 해당 flowId가 Google 인증을 마친 기존 회원의 시도인가?
3. 선택한 쿠키의 binding digest가 그 기록과 같은가?
4. 완료 기한 전이며 아직 소비하지 않았는가?
5. 세션 발급 직전에도 회원이 활성이고 완료 기한이 지나지 않았는가?

모두 맞으면 시도 소비, 기존 WEB 세션 교체, 새 세션 저장과 access 발급을 한 transaction에서 처리한다. 중간 실패는 함께 롤백한다. 성공 응답은 access·계정·회사 문맥을 body로 전달하고 refresh 쿠키를 설정하며, **사용한 시도 쿠키만** 지운다.

### 3.5 신규 사용자도 같은 시도 쿠키로 가입한다

새 sub이면 Backend는 동일 flowId를 ID로 하는 가입 거래에 binding digest, returnOrigin, 확인 이메일, 프로필 제안과 내부 복귀 경로를 저장한다. 가입 테이블의 `token_digest`는 별도 가입 token이 아니라 같은 browser binding의 digest다.

시도 쿠키는 가입 기한까지 유지하고 `<returnOrigin>/auth/signup?returnTo=...&flowId=...`로 이동한다. 가입 화면은 다음 두 요청에 모두 flowId와 쿠키를 사용한다.

| 요청 | 목적 |
| --- | --- |
| `GET /api/v1/auth/social-signups/current?flowId=...` | 가입 후보의 확인 이메일·프로필 제안·현재 필수 약관 조회 |
| `POST /api/v1/auth/social-signups?flowId=...` | 사용자가 입력한 프로필과 약관 동의로 가입 확정 |

두 요청 모두 `credentials: "include"`를 사용한다. Backend는 조회부터 시도·binding·저장 Origin·현재 허용 목록·기한을 확인한다. 가입 거래 자체에 필요한 검증 정보가 있으므로 OAuth 거래의 정리 여부에 의존해 가입 정보를 조회하지 않는다.

가입 완료는 회원·Google identity·약관 동의·세션·시도 소비를 한 transaction으로 확정한다. 성공하면 access 응답과 refresh 쿠키를 발급하고 해당 시도 쿠키를 지운다. 신규 가입 뒤 기존 회원용 session-completions API를 다시 호출하지 않는다.

## 4. 쿠키와 복귀 주소는 서로 다른 문제다

### 시도 쿠키의 범위와 만료

시도 쿠키는 host-only, HttpOnly, SameSite=Lax이며 Secure 여부는 인증 HTTP 설정을 따른다. Path는 `/api/v1/auth`다. 이 경로 아래의 OAuth callback, 로그인 완료와 가입 API에 같은 쿠키를 보낼 수 있도록 정한 범위다. Path는 쿠키에 저장된 전송 조건이며 두 URL을 나열하는 목록이 아니다.

시작 시 쿠키 Max-Age는 OAuth 만료까지, 인증 후에는 로그인 또는 가입 완료의 절대 기한까지 남은 시간이다. 중간에 화면을 닫더라도 브라우저가 이 기한에 따라 쿠키를 만료시킨다. 서버의 DB 정리 작업은 브라우저 쿠키를 직접 삭제하는 작업이 아니다.

현재 기본 수명은 OAuth 인증 5분, 기존 회원 완료 대기 5분, 신규 가입 대기 15분, access 30분, refresh 세션 7일이다. 정확한 값은 소유 설정과 환경별 override를 확인한다.

새 로그인을 시작할 때 요청의 시도 쿠키가 8개 이상이면 거절한다. callback·완료 요청은 8개까지 읽으며 9개 이상은 거절한다. DB 전체 로그인 횟수 제한이 아니라 브라우저 요청에 실린 임시 쿠키의 개수·형식 제한이다.

### 서로 다른 origin과 쿠키 전송

CORS와 쿠키 전송 조건은 함께 맞춰야 한다. CORS가 허용되어도 SameSite나 Secure 조건 때문에 쿠키가 빠질 수 있고, `credentials: "include"`가 그 조건을 해제하지는 않는다.

예를 들어 같은 scheme의 `https://local.example.test:3000`과 `https://api.example.test`는 서로 다른 origin이지만 같은 site로 구성할 수 있다. 반면 `http://localhost:3000`과 원격 HTTPS API의 fetch에 SameSite=Lax 쿠키가 전송된다고 전제하면 안 된다. 로컬 테스트도 프론트 주소·HTTPS·Backend 주소·허용 목록·Google callback 등록을 함께 맞춘다.

### 로그인 시도는 분리하지만 장기 로그인은 공유한다

서로 다른 시도는 서로 다른 쿠키 이름과 flowId를 사용하므로 한 시도의 성공이 다른 시도 쿠키를 지우지 않는다. 그러나 다음 두 정책은 별개다.

- 같은 브라우저가 같은 Backend의 refresh 쿠키를 공유하면 나중의 로그인 응답이 그 쿠키를 바꿀 수 있다. 프론트별로 A·B 계정 로그인을 장기간 분리하는 보장은 없다.
- 같은 Account의 새 WEB 세션은 이전 WEB 세션을 교체한다. 서로 다른 브라우저라도 같은 Account면 이 정책이 적용된다.

또한 같은 Google sub의 신규 가입을 다시 인증하면 기존 PENDING 가입 거래가 교체된다. 시도 쿠키를 분리했다고 같은 사람의 가입 후보가 모두 유효하게 유지되는 것은 아니다.

Web 참고 구현의 세션 변경 직렬화는 동일 origin Web Lock을 사용한다. 서로 다른 프론트 origin 사이까지 이 lock으로 직렬화되지는 않는다. callback·가입 화면은 일반 refresh bootstrap을 건너뛰며, 같은 완료 요청을 중복 시작하지 않도록 처리한다.

## 5. 실패와 재시도

| 상황 | 결과와 복구 |
| --- | --- |
| returnOrigin 생략·중복·미허용 | 시작 요청 거절. 기본 프론트로 대체하지 않는다. |
| callback의 state·binding·거래를 확인하지 못함 | 공통 오류 응답. 검증하지 못한 프론트로 redirect하거나 임의 쿠키를 지우지 않는다. |
| 저장 주소가 현재 허용 목록에서 빠짐 | callback 처리를 실패로 끝내고 redirect하지 않는다. |
| 시도·복귀 주소를 확인한 뒤 Google 거부·인증 오류 | 그 프론트의 callback에 공개 오류 code로 redirect하고 해당 시도 쿠키를 지운다. |
| 완료·가입의 flowId·Origin·binding·기한·상태 불일치 | 요청 거절. 실패 응답으로 다른 정상 시도의 쿠키를 지우지 않는다. |
| 약관 버전 변경·입력 오류 | 현재 약관·입력을 다시 확인한다. 같은 시도가 유효한 동안만 이어갈 수 있다. |
| 같은 시도를 동시에 완료하거나 이미 소비한 시도 재사용 | 성공은 한 번만 허용한다. 추가 세션이나 중복 회원을 만들지 않는다. |
| DB 확정 전 세션·token 발급 처리 실패 | 동일 transaction의 변경을 롤백한다. |
| DB 확정 뒤 성공 응답 유실 | 초기 refresh 원문을 DB에 보관하지 않아 같은 응답을 재전달하지 않는다. Google 로그인을 다시 시작한다. |

Google 인증 성공과 Mate 로그인 완료는 다르다. OAuth 거래의 COMPLETED는 Google 인증 처리가 끝났다는 뜻이며, 기존 회원 세션 발급 여부는 별도 완료 소비 시각으로 판단한다.

## 6. 로그인 이후 access·refresh·로그아웃

Web 참고 구현은 access JWT를 메모리에 두고 보호 API의 Bearer 인증에 사용한다. 새로고침으로 메모리 값이 사라지면 `POST /api/v1/auth/token/refresh`로 로그인 상태를 확인한다.

refresh 요청은 현재 허용된 Origin과 refresh 쿠키로 세션·계정 상태를 확인한다. 같은 session ID에서 refresh digest를 회전시키고 access를 새로 발급하되 절대 만료를 연장하지 않는다. 로그인하거나 회전한 지 30초 안에 현재 credential로 다시 요청하면 회전하지 않고 access만 새로 발급한다. 이 요청은 로그인 시작 당시 returnOrigin과 다시 결합하는 완료 API가 아니다.

새로고침을 연달아 하거나 탭 여러 개를 함께 열면 회전 직전의 credential이 늦게 도착할 수 있다. 회전한 지 30초 안이면 횟수와 관계없이 받아 이미 발급한 현재 credential을 다시 준다. 훔친 직전 credential도 이 시간에는 통하지만, 겹친 요청과 구분할 방법이 없어 시간을 짧게 둔 선택이다. 회전한 지 30초가 지난 직전 credential이나 그보다 더 오래된 credential을 제출하면 digest mismatch로 세션을 폐기한다.

다음 refresh credential은 직전 credential과 서버 비밀키로 계산한다. 그래서 원문을 DB에 보관하지 않고도 늦게 온 요청에 같은 값을 다시 줄 수 있다. 로그인할 때 만드는 첫 credential은 무작위 값이다.

보호 API도 JWT 서명·만료뿐 아니라 DB의 세션·회원 상태를 확인한다. 새 로그인으로 교체된 이전 세션의 access도 사용할 수 없다.

로그아웃은 현재 refresh이거나 회전한 지 30초 안의 직전 refresh면 세션을 폐기하고 쿠키를 지운다. 쿠키가 없거나 세션을 찾지 못한 경우에도 멱등하게 처리하지만, 미허용 Origin은 쿠키를 변경하지 않고 거절한다.

## 7. 저장 위치별 비밀값과 상태

| 위치 | 저장하는 정보 |
| --- | --- |
| 시도별 HttpOnly 쿠키 | browser binding 원문. Origin이나 JWT를 넣지 않는다. |
| OAuth 거래 | 시도 ID, returnOrigin·returnTo, state·binding·nonce digest, 암호화 PKCE verifier, 처리 상태·기한. 기존 회원이면 인증된 Account와 완료 기한·소비 시각도 저장한다. |
| 가입 거래 | 같은 시도 ID, binding digest, returnOrigin·returnTo, Google subject·확인 이메일·프로필 제안·기한·상태 |
| WEB 세션 | 회원·세션 ID, refresh digest, 절대 만료·회전·폐기·교체 이력 |
| 표준 refresh 쿠키 | refresh credential 원문 |
| Web 메모리 | access JWT와 인증 응답 |

state·binding·nonce 원문, Google code·ID/access/refresh token, Mate access·refresh 원문은 DB에 보관하지 않는다. PKCE verifier는 code 교환 전까지만 암호화해서 보관한다. 프론트 redirect URL에는 Mate access·refresh credential을 넣지 않는다.

## 8. 계약의 근거와 환경 확인

| 확인할 질문 | 소유 코드·테스트 |
| --- | --- |
| 출발 주소를 언제 저장하고 재검증하는가? | [GoogleOAuthService](../../../../mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/auth/oauth/GoogleOAuthService.kt), [OAuthFrontendOriginPolicy](../../../../mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/auth/oauth/OAuthFrontendOriginPolicy.kt) |
| callback은 어디로 보내고 어떤 쿠키를 유지하는가? | [GoogleOAuthController](../../../../mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/adapter/input/web/auth/oauth/GoogleOAuthController.kt), [OAuthAttemptCookieWriter](../../../../mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/adapter/input/web/auth/oauth/OAuthAttemptCookieWriter.kt) |
| 언제 세션을 발급하며 중복·실패를 어떻게 처리하는가? | [로그인 완료 transaction](../../../../mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/auth/InitialBrowserSessionCompletionTransactionService.kt), [로그인 완료 통합 테스트](../../../../mate-backend/mate-api/src/test/java/kr/co/mate/mate_api/application/service/auth/InitialBrowserSessionCompletionIntegrationTest.kt) |
| 가입을 어느 시도에 연결하는가? | [SocialSignupAttemptPolicy](../../../../mate-backend/mate-api/src/main/java/kr/co/mate/mate_api/application/service/auth/socialsignup/SocialSignupAttemptPolicy.kt), [가입 시도 통합 테스트](../../../../mate-backend/mate-api/src/test/java/kr/co/mate/mate_api/application/service/auth/socialsignup/SocialSignupAttemptIntegrationTest.kt) |
| 프론트 요청은 어떻게 작성하는가? | [참고 클라이언트](../../../../mate-web-reference/src/data/auth/client.ts) |

정확한 API schema와 오류 code는 Backend OpenAPI·controller·테스트가 소유한다. 코드의 계약만으로 실제 프론트가 연동됐다고 추정하지 않는다. 실행 환경에서는 허용 Origin, Google Console의 Backend callback URI, HTTPS와 쿠키 전송, 최신 DB migration, 브라우저의 실제 왕복을 확인한다. 비밀값과 실제 환경값을 이 문서에 복사하지 않는다.

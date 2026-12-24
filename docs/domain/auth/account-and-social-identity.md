# Account와 Google 소셜 identity

> 이 문서는 Mate가 사람을 이메일로 로그인시키지 않고 `Google + sub`로 식별하는 이유와, 가입·로그인·계정 확인에서 각 값이 맡는 역할을 설명한다. 브라우저 왕복의 실제 순서는 [Google 브라우저 로그인 Runtime](../../runtime/auth/google-browser-login.md)을 함께 본다.

## 1. 먼저 해결하려는 상황

사용자가 오늘은 `old@example.com`, 다음 달에는 `new@example.com`으로 Google에 표시될 수 있다. 반대로 문자열이 같은 이메일이라고 해서 언제나 같은 외부 계정이라는 보장도 없다.

Mate가 이메일 문자열만으로 기존 사용자를 찾으면 다음 두 오류가 생길 수 있다.

- 같은 Google 계정의 이메일이 바뀌었는데 새 사람으로 오인한다.
- 이메일 문자열만 같은 별도 Google identity를 기존 Mate Account에 자동 연결한다.

그래서 Mate는 “누구인가”와 “어디로 연락할 것인가”를 분리한다.

```text
누구인가
= provider(GOOGLE) + Google subject(sub)

Mate 안에서 어떤 상태인가
= Account

연락·표시용 이메일은 무엇인가
= Account 이메일 snapshot

Google이 최근 실제 확인한 이메일은 무엇인가
= social identity의 last verified email
```

## 2. 용어를 쉬운 말로 풀기

| 용어 | 쉬운 뜻 | 왜 따로 필요한가 |
| --- | --- | --- |
| Google `sub` | Google이 한 계정에 부여해 ID token의 subject claim으로 보내는 값 | 이메일이 바뀌어도 같은 외부 identity를 찾기 위해 필요하다. |
| social identity | `GOOGLE + sub`와 Mate Account의 연결 | Google의 식별 체계와 Mate의 업무 계정을 분리한다. |
| Account | Mate 안의 사용자 상태를 담는 주체 | 활성·비활성 상태, profile, 약관 동의, 회사 소속을 Mate가 관리한다. |
| Google 확인 이메일 | Google ID token에 이메일이 있고 `email_verified=true`일 때만 인정한 값 | 새 가입의 최소 확인 근거와 최근 Google 확인값으로 사용한다. |
| Account 이메일 | 가입 시 Google 확인 이메일로 시작하는 연락용 profile snapshot | API 응답과 팀 연락 정보에 쓰지만 로그인 key로 사용하지 않는다. |
| login session | Account가 한 브라우저 클라이언트에서 로그인한 서버 상태 | 새 access token 발급, 로그아웃, 새 로그인에 의한 교체를 추적한다. |

현재 provider enum과 DB 제약은 `GOOGLE`만 허용한다. provider를 추가하는 일은 버튼 하나를 켜는 작업이 아니라 별도 subject·claim·계정 연결 정책이 필요한 변경이다.

## 3. Account, identity, 이메일의 관계

```mermaid
flowchart LR
    G["Google account"] -->|"ID token의 sub"| I["social identity<br/>GOOGLE + sub"]
    I -->|"account_id"| A["Mate Account"]
    I --> V["최근 Google 확인 이메일"]
    A --> C["연락용 이메일 snapshot"]
    A --> P["profile·상태·약관·회사 소속"]
    A --> S["WEB login session"]
```

현재 DB는 `(provider, subject)`를 전체에서 하나만 허용하고, 한 Account에는 provider별 identity를 하나만 허용한다. 따라서 같은 Google `sub`를 두 Account에 연결하거나 한 Account에 Google identity 두 개를 붙일 수 없다.

반면 Account 이메일에는 유일성 제약이 없다. 이메일이 같다는 사실만으로 두 Account를 병합하거나 기존 identity에 연결하지 않는다는 뜻이다.

## 4. 세 이메일처럼 보이는 두 종류의 값

### 4.1 가입 거래의 `verified_email`

아직 Account가 없는 `sub`가 callback에 도착하면 Mate는 Google ID token의 `email_verified`가 명시적으로 `true`이고 이메일 형식도 유효할 때만 가입 후보를 만든다. 이 값은 15분짜리 가입 거래에 저장된다.

가입 화면은 이 이메일을 읽기 전용으로 보여 주고, 가입이 완료되면 다음 두 곳의 시작값이 된다.

- Account의 연락용 이메일
- social identity의 마지막 Google 확인 이메일과 확인 시각

### 4.2 Account의 연락용 이메일

`accounts.email`은 로그인 identity가 아니라 Account profile의 연락용 snapshot이다. 인증 응답과 팀원 연락 정보도 이 값을 사용한다.

가입할 때 Google 확인 이메일을 Account 연락용 이메일에 복사한다. 이후 Google 로그인을 다시 해도 이 값을 새 Google 이메일로 자동으로 덮어쓰지 않는다.

### 4.3 social identity의 최근 Google 확인 이메일

`account_social_identities.last_verified_email`은 Google이 최근 인증에서 확인한 이메일 snapshot이다. 기존 identity가 다시 로그인했을 때 이번 ID token에 확인 이메일이 있으면 더 최신 인증 결과로 갱신한다. 이번 응답에 확인 이메일이 없으면 이전 확인값을 지우지 않는다.

이 값은 회사 소속 신청·초대처럼 “Google이 실제 확인한 이메일”이 필요한 경계에서 연락용 이메일과 구분해 사용할 수 있다. 그래도 로그인 key는 여전히 이메일이 아니라 `GOOGLE + sub`다.

## 5. 같은 값과 다른 값에 따른 판정

| 상황 | Mate의 판정 | 이유 |
| --- | --- | --- |
| 같은 `GOOGLE + sub`, Google 이메일 변경 | 기존 Account 로그인 | subject identity가 같기 때문이다. 최근 확인 이메일만 갱신할 수 있다. |
| 같은 `GOOGLE + sub`, 이번 이메일 누락 또는 미확인 | 기존 Account 로그인 가능 | 이미 연결된 identity를 이메일로 다시 식별하지 않기 때문이다. |
| 새 `sub`, 기존 Account와 이메일 문자열만 같음 | 신규 가입 후보 | 이메일 일치만으로 기존 Account에 연결하지 않는다. |
| 새 `sub`, Google 확인 이메일 없음 | 가입 중단 | 새 Account를 만들 최소 확인 이메일이 없다. |
| 이미 다른 Account에 연결된 `sub`로 가입 완료 경합 | 가입 실패 | provider subject unique 경계를 지킨다. |
| Account가 비활성 또는 삭제 상태 | 로그인·세션 확인 실패 | 외부 인증 성공과 Mate Account 사용 가능 상태는 별개다. |

## 6. 가입은 무엇을 확정하는가

새 `sub`의 callback은 Account를 즉시 만들지 않는다. 먼저 짧은 가입 거래를 만들고 브라우저를 가입 화면으로 보낸다.

사용자는 다음을 확인하거나 입력한다.

- Google이 확인한 가입 이메일: 읽기 전용
- 이름: 필수
- 생년월일: 선택
- 휴대폰 번호: 선택이며, 현재 화면 계약상 인증된 번호나 로그인·계정 복구 수단이 아니다.
- 현재 필수 이용약관과 개인정보 처리방침의 정확한 버전 동의: 필수

가입 완료 transaction은 다음을 함께 확정한다.

1. 활성 Account 생성
2. Account와 `GOOGLE + sub` 연결
3. 현재 필수 약관 버전의 동의 기록
4. 하나의 WEB login session 생성
5. access token 발급
6. 가입 시도 소비

중간 일부만 저장하지 않도록 한 DB transaction에서 처리한다. 같은 가입 시도를 다시 완료하거나 이미 연결된 subject로 다시 가입하는 요청은 새 Account를 하나 더 만들지 않는다.

## 7. 로그인과 “계정 확인”은 무엇이 다른가

### 기존 identity 로그인

Google callback 검증 뒤 `GOOGLE + sub`가 이미 저장돼 있으면 Mate는 연결된 Account가 활성인지 확인하고 로그인 완료 대기 상태를 저장한다. Google 인증 성공만으로 새 WEB 세션을 만들지는 않는다.

프론트의 완료 요청이 같은 로그인 시도·브라우저·출발 프론트에서 왔는지 확인한 뒤, Account 상태를 다시 검사하고 새 WEB 세션을 만든다. 기존 세션 교체와 시도 소비도 이 완료 transaction에서 함께 확정한다. callback 이후 사용자가 완료하지 않으면 그 이유만으로 기존 세션이 교체되지 않는다.

### 브라우저가 로그인 상태를 다시 확인

일반 화면을 처음 열 때 Web 참고 구현은 별도 `/me` endpoint가 아니라 `POST /api/v1/auth/token/refresh`를 호출한다. Backend는 refresh cookie가 가리키는 session과 Account를 확인하고 다음을 함께 돌려준다.

- 새 access token
- 같은 session ID에 묶인 현재 refresh credential. 매번 새로 바꾸지는 않으며, 바꾸는 조건은 [로그인 이후 access·refresh·로그아웃](../../runtime/auth/google-browser-login.md#6-로그인-이후-accessrefresh로그아웃)에서 설명한다.
- Account ID와 연락용 이메일
- 활성 회사 소속과 역할이 있으면 그 문맥
- 회사 온보딩 상태와 가능한 동작

따라서 현재 문서에서 “계정 확인”은 이메일로 Account를 검색한다는 뜻이 아니다. 브라우저가 가진 session을 기준으로 Account가 여전히 활성이고 현재 session이 유효한지 확인한다는 뜻이다.

보호 API는 access JWT의 서명과 만료만 보지 않는다. JWT의 Account ID와 session ID가 현재 DB session과 일치하고, session과 Account가 아직 활성인지도 요청마다 확인한다. 새 로그인으로 이전 session이 교체되면 그 session에 묶인 access token도 더 이상 정상 인증으로 인정되지 않는다.

## 8. 저장하는 값과 저장하지 않는 값

### 장기 또는 이력으로 저장하는 값

| 저장 위치 | 현재 저장하는 값 | 역할 |
| --- | --- | --- |
| `accounts` | 연락용 이메일, 이름, 생년월일, 휴대폰, profile image URL, 상태, 가입 시 이메일 확인 시각 | Mate 사용자 profile과 상태 |
| `account_social_identities` | Account ID, provider, `sub`, 생성·마지막 인증 시각, 최근 Google 확인 이메일과 시각 | 이메일과 독립된 로그인 identity |
| `account_agreement_acceptances` | Account ID, 약관 code·version, 동의 시각 | 가입 당시 동의 증거 |
| `account_login_sessions` | session ID, Account ID, refresh credential digest, 절대 만료, 마지막 갱신, 폐기 사유와 교체 session | 서버가 추적하는 브라우저 로그인 상태 |

가입 거래와 OAuth 거래처럼 제한 시간 동안만 필요한 값은 runtime 문서의 [저장 위치별 비밀값](../../runtime/auth/google-browser-login.md#7-저장-위치별-비밀값과-상태)에서 설명한다.

### 현재 인증 모델에서 저장하지 않는 것

- Google 이메일을 로그인 key로 쓰는 별도 색인
- Google 비밀번호
- Mate 사용자용 로컬 password hash
- Google access token 또는 Google refresh token
- Mate access JWT 원문을 session DB 행에 저장한 값
- Mate refresh credential 원문: DB에는 digest만 저장한다.

## 9. 책임 경계

- Google은 `sub`와 서명된 claim을 발급하지만 Mate Account 상태나 회사 권한을 결정하지 않는다.
- Mate Backend는 identity 연결, Account 상태, 가입 동의와 session을 결정한다.
- 신규 가입 이메일의 확인 근거는 Google의 `email_verified=true`다. 알림 수신 이메일의 선택·인증은 로그인 identity와 구분한다.
- 실제 Account·identity 연결 상태는 운영 데이터로 확인한다. Google 이메일 정책과 Mate의 identity 연결 규칙을 같은 것으로 추정하지 않는다.

## 관련 문서

- [인증 도메인 문서 안내](README.md)
- [Google 브라우저 로그인 Runtime](../../runtime/auth/google-browser-login.md)
- [Google OAuth 브라우저 세션 결정](../../decisions/ADR-0009-google-oauth-only-browser-session.md)

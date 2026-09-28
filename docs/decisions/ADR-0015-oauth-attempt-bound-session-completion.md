# ADR-0015 로그인 시도에 연결한 프론트 복귀와 세션 완료

## 상태

Accepted. [ADR-0009](ADR-0009-google-oauth-only-browser-session.md)의 callback 시점 세션 발급, 별도 completion credential과 제한 시간 내 멱등 재교환 부분을 대체한다. Google 단일 제공자, subject 기반 identity, state·binding·nonce·PKCE와 메모리 access 정책은 유지한다.

## 맥락과 문제

여러 프론트가 한 Backend로 Google 로그인을 시작하면 Google callback 주소만으로는 어느 프론트로 돌아갈지 알 수 없다. 고정 이름의 임시 쿠키는 다른 탭의 로그인으로 덮어써질 수 있다. 복귀 화면을 분리하더라도 완료 요청을 시작한 브라우저·시도·프론트에 연결하지 않으면 다른 시도의 인증 결과를 사용할 수 있다.

Google 인증 결과를 확인하는 시점과 프론트가 로그인 결과를 받는 시점도 다르다. callback에서 미리 세션을 만들면 사용자가 완료 화면에 도착하지 않아도 기존 세션이 교체된다. 초기 refresh를 완료 credential로 재사용하면 세션과 완료 대기의 수명·복구 책임이 섞인다.

## 검토한 대안

| 대안 | 판단 |
| --- | --- |
| 고정 프론트로 복귀 | 여러 프론트의 출발 위치를 보존하지 못한다. |
| 시작 GET의 Origin만으로 출발 화면 추론 | 브라우저 navigation의 Origin 존재를 전제할 수 없다. 명시 입력과 허용 목록 검증을 사용한다. |
| flowId만으로 완료 | 공개된 번호만으로 브라우저를 증명할 수 없어 선택하지 않는다. |
| callback에서 refresh를 발급하고 완료 때 재사용 | 프론트 완료 전 세션 교체와 refresh·완료 수명 결합을 남긴다. |
| 별도 완료·가입 쿠키 추가 | 기존 시도 binding으로 확인 가능한 브라우저를 위해 별도 비밀값과 교체 경로를 늘리므로 선택하지 않는다. |
| 프론트별 refresh 쿠키도 분리 | 출발 프론트 복귀와 별개의 장기 로그인 격리 정책이다. 공유 refresh 정책을 유지한다. |

## 결정

로그인 시작에 필수 returnOrigin을 받아 현재 허용 목록과 정확히 비교한 뒤 OAuth 거래에 저장한다. 내부 경로 returnTo와 분리하며 생략 시 기본 프론트로 대체하지 않는다. callback에서 저장 주소를 다시 확인하고, 완료·가입 요청의 Origin이 저장 주소와 현재 허용 목록 모두에 맞아야 한다.

로그인마다 UUID flowId와 별도 난수 binding을 만든다. flowId는 거래를 선택하고, `mate_oauth_attempt_<flowId>` HttpOnly 쿠키의 binding은 브라우저를 확인한다. 같은 쿠키를 Google callback부터 기존 회원 완료 또는 신규 가입 완료까지 사용한다. 쿠키 Path는 두 흐름의 공통 경로인 `/api/v1/auth`다.

기존 회원 callback은 인증된 회원과 완료 기한만 저장한다. 프론트 완료 요청에서 세션 교체·발급과 시도 소비를 원자적으로 확정한다. 신규 가입은 동일 flowId·binding digest·Origin을 가입 거래에 저장하고 회원·identity·약관·세션·소비를 함께 확정한다. 쿠키 이름과 공개 flowId만 믿지 않고 서버 기록의 binding·기한·미소비 상태까지 검사한다.

성공한 시도는 한 번만 소비한다. 응답을 잃어도 초기 refresh 원문을 저장하거나 같은 인증 응답을 재전달하지 않는다. 이 경우 Google 로그인부터 다시 시작한다. 검증되지 않은 callback을 임의의 기본 프론트로 보내지 않는다.

## 결과와 감수하는 제약

- 출발 프론트와 완료 요청의 프론트가 같은 시도에 연결된다. 다른 시도의 성공이 정상 쿠키를 지우지 않는다.
- Google 인증만 끝난 시점에는 기존 WEB 세션이 교체되지 않는다. 기존 회원의 최종 완료 또는 신규 가입 확정 때 세션을 발급한다.
- 프론트는 returnOrigin과 flowId 계약, 완료·가입 화면의 API 호출과 중복 실행 방지를 함께 구현해야 한다.
- 성공 응답 유실 시 로그인 재시작이 필요하다. DB rollback과 이미 커밋된 응답 유실은 구분한다.
- 공유 refresh 쿠키와 Account별 단일 WEB 세션 때문에 프론트별 장기 로그인 격리는 보장하지 않는다. 동일 origin Web Lock도 다른 origin까지 직렬화하지 않는다.
- 같은 Google subject의 새로운 가입 후보는 이전 PENDING 후보를 교체한다. 모든 동시 가입 시도가 독립적으로 성공하는 정책은 아니다.

## 계약 검증 기준

미허용·변조 Origin, 다른 flowId·binding, 만료·소비된 시도, 동시 완료와 transaction 중간 실패를 확인한다. callback에서 세션을 발급하지 않고, 최종 완료에서만 소비·세션을 함께 확정하는지를 검사한다. 브라우저의 쿠키 전송과 Google 왕복은 실행 환경에서도 별도로 확인한다.

요청 순서, 저장 위치와 소유 코드·테스트는 [Google 브라우저 로그인 Runtime](../runtime/auth/google-browser-login.md)에 모은다.

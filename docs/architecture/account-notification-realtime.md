# 사용자 알림 실시간 변경 신호

## 목적

사용자 알림의 원본은 Backend DB다. WebSocket 메시지는 알림 내용이나 정확한 미확인 수를 대신하지 않고, 로그인한 사용자에게 "원본을 다시 조회할 때"임을 알려주는 짧은 신호다.

이 경계를 유지하면 신호가 중복되거나 연결이 잠시 끊겨도 그 자체로 저장된 알림과 읽음·숨김 상태는 변하지 않는다. Web은 최초 진입, 재연결, 변경 신호 수신 때 REST로 현재 상태를 다시 맞춘다.

## 실행 흐름

1. Backend transaction이 사용자에게 바로 보이는 알림 행을 새로 만들거나, 밤 시간 보류를 풀거나, 숨기지 않은 알림을 최초로 읽음 처리하거나, 받은 알림을 최초로 숨긴다. 보류할 알림은 저장할 때가 아니라 보류가 풀릴 때 신호를 보낸다.
2. PostgreSQL은 transaction이 commit된 뒤 계정 식별자만 `NOTIFY`한다. rollback되면 행 변경과 신호가 함께 취소되고, 실제 변경이 없는 요청도 신호를 보내지 않는다.
3. 모든 Backend 인스턴스의 전용 `LISTEN` connection이 같은 신호를 받는다.
4. 각 인스턴스는 자신에게 연결된 해당 계정의 STOMP session에 `NOTIFICATION_CHANGED`만 보낸다.
5. Web은 신호를 받으면 미확인 수와 필요한 알림 목록을 REST로 다시 조회한다.

삭제는 행을 지우는 대신 `deleted_at`에 최초 서버 시각을 기록한다. 이미 숨긴 알림을 다시 삭제하면 행이 바뀌지 않으므로 신호도 보내지 않는다. 어떤 알림이 삭제 대상인지와 구독 해제와의 차이는 [받은 알림 삭제](../domain/notification/overview.md#받은-알림-삭제)를 따른다.

PostgreSQL은 Backend 인스턴스 사이의 fan-out만 담당한다. Spring Simple Broker는 한 인스턴스가 보유한 local session으로 전달하는 역할만 한다. 따라서 외부 message broker 없이 여러 Backend 인스턴스에 연결된 사용자를 모두 깨울 수 있다.

## 인증과 격리

- 브라우저는 설정된 frontend Origin에서만 WebSocket handshake를 시작할 수 있다.
- handshake URL이나 query에는 access token을 넣지 않는다. 기존 access JWT는 STOMP `CONNECT`의 단일 `Authorization: Bearer ...` header로 보낸다.
- Backend는 JWT, WEB login session, 활성 계정을 기존 HTTP 인증과 같은 계약으로 확인하고 계정 ID를 STOMP Principal로 사용한다.
- client는 자기 user queue 하나만 구독할 수 있다. 다른 destination 구독과 client `SEND`는 거부한다.
- 계정 ID는 server-side routing에만 사용하며 WebSocket payload, 로그, metric tag에는 넣지 않는다.

## 실패와 복구

`LISTEN/NOTIFY`는 재생 가능한 event log가 아니다. listener가 끊긴 동안의 신호는 나중에 복구되지 않을 수 있고, 같은 계정 신호가 여러 번 도착할 수도 있다. 이 제약은 허용한다. 신호가 데이터가 아니라 REST 재조회 힌트이기 때문이다.

- listener는 일반 요청용 connection pool을 점유하지 않는 전용 bounded connection을 사용한다.
- 연결이 끊기면 한 worker가 제한된 backoff로 재연결하며 중복 listener session을 만들지 않는다.
- listener 장애는 별도 health에서 `DEGRADED`로 보이지만 REST readiness를 내리지 않는다.
- Web은 재연결 뒤에도 REST를 다시 조회해 신호 유실 구간을 수렴한다.
- 정확한 미확인 수와 알림 내용은 항상 DB와 REST 응답을 기준으로 판단한다.

## 책임 경계

- Backend DB와 REST: 알림 행과 읽음·숨김 상태의 원본, 숨긴 행과 보류 중인 행을 제외한 목록·집계와 정확한 미확인 수
- PostgreSQL `LISTEN/NOTIFY`: commit된 변경을 모든 Backend 인스턴스에 알리는 짧은 신호
- Backend WebSocket/STOMP: 인증된 계정의 local session 격리와 변경 신호 전달
- Web: 연결·재연결, user queue 구독, 신호 수신 뒤 REST 재동기화

알림 원본을 WebSocket payload에 싣거나, 신호 전달 성공을 DB transaction 성공 조건으로 만들거나, listener 장애 때문에 일반 REST 요청을 중단시키지 않는다.

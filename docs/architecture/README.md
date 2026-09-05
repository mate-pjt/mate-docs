# 기술 아키텍처

이 디렉터리는 Mate의 기술 경계와 개발·운영 원칙을 설명한다. 시스템 전체 구성은 C4 개요에서 한 번만 다루고, 여기서는 특정 기술과 책임 경계를 더 깊게 설명한다.

## 처음 읽는 순서

1. [Mate 시스템 개요](../overview/system-overview.md)에서 사용자, 외부 시스템, 실행 구성요소의 관계를 이해한다.
2. [jOOQ와 트랜잭션 경계](persistence/jooq-and-transaction-boundaries.md)에서 Backend의 모델 분리와 DB 원자성 경계를 이해한다.
3. 중요한 선택의 배경이 필요하면 [ADR-0002: JPA 대신 jOOQ 사용](../decisions/ADR-0002-use-jooq-instead-of-jpa.md)을 읽는다.

## 핵심 기술 경계

- Flyway migration이 관계형 DB schema의 원본이고, jOOQ generated type은 그 schema에서 만들어진다.
- Generated table과 record는 persistence adapter 밖으로 내보내지 않는다. Domain과 application은 jOOQ를 모르는 Kotlin 타입을 사용한다.
- Application service는 유스케이스의 순서와 외부 시스템 호출을 조율한다. DB 잠금·멱등성·상태 전이처럼 함께 성공하거나 실패해야 하는 작업은 짧은 persistence atomic primitive로 제공한다.
- 트랜잭션 안에서는 DB 작업만 수행한다. HTTP, 객체 저장소, 메일, 긴 파싱은 트랜잭션 밖에서 실행하고 전후 상태 변경을 짧게 나눈다.
- Migration 변경, generated source 갱신, adapter mapping, 실제 PostgreSQL 검증은 하나의 변경 흐름으로 다룬다.

사용자 알림의 DB 변경과 PostgreSQL·WebSocket·REST 사이의 책임은 [사용자 알림 실시간 변경 신호](account-notification-realtime.md)에서 설명한다.

## 관련 문서

- [Engineering](../engineering/README.md): 작업 관리, workflow와 문서 운영 원칙
- [Runtime](../runtime/README.md): 수집, 인증, 회사 검증 등 실행 흐름과 운영 경계
- [Architecture Decision Records](../decisions/README.md): 기술·도메인 선택의 배경, 대안과 결과

이 문서들은 장기 계약을 설명한다. 진행 중인 작업, 담당자, 승인 상태와 다음 행동은 Linear와 issue-specific implementation plan에서 확인한다.

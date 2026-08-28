# ADR-0002 JPA 대신 jOOQ를 표준 영속성 기술로 사용

## 상태

Accepted

## 상황과 문제

Mate Backend는 공고 수집, 중복 접수, 작업 선점, 부분 성공 집계와 관리자 목록처럼 SQL의 동작이 제품 계약에 직접 영향을 주는 기능이 많다. 예를 들어 여러 테이블을 한 번에 조회하고, 충돌 시 갱신하는 upsert를 수행하며, 행 잠금과 정렬 기준을 명시해야 한다.

JPA(Java Persistence API)는 객체와 테이블을 연결하는 ORM 표준이다. ORM은 객체 변경을 추적해 SQL을 대신 만드는 데 편리하지만, 실제로 실행되는 join·잠금·upsert·pagination SQL을 간접적으로 표현하게 된다. jOOQ는 DB schema에서 생성한 Kotlin/Java 타입으로 SQL을 조립하므로 SQL의 구조를 코드에 그대로 드러낸다.

Schema와 코드가 어긋난 쿼리를 가능한 한 build 시점에 발견하면서도, 상위 계층이 DB 구현에 종속되지 않는 기준이 필요했다.

## 검토한 대안

### JPA를 기본으로 사용

단순 CRUD와 변경 감지는 편리하다. 그러나 Mate의 핵심 쿼리는 fetch 전략, 영속성 context와 ORM 방언을 이해해야 의도한 SQL을 보장할 수 있고, PostgreSQL 고유 기능을 표현할 때 우회가 늘어난다.

### JPA와 jOOQ를 기능마다 혼용

각 기술에 맞는 기능을 선택할 수 있다. 대신 같은 transaction에서 entity와 SQL row의 상태를 함께 추론해야 하고, mapping·테스트·장애 분석 방식이 둘로 갈린다.

### jOOQ를 표준으로 사용

SQL과 DB 기능을 명시적으로 통제할 수 있다. 대신 변경 감지와 연관관계 자동 로딩이 없으므로 저장과 mapping을 직접 작성해야 한다.

## 결정

Mate Backend의 관계형 DB 접근 표준은 jOOQ로 한다. 새 영속성 기능에 JPA나 Hibernate를 도입하지 않는다.

Flyway migration을 schema의 원본으로 삼는다. Build의 jOOQ code generation은 migration을 PostgreSQL에 적용한 뒤 table, column과 enum 타입을 생성한다. 따라서 application code가 참조하는 DB 이름과 타입은 현재 migration에서 유도된다.

Persistence adapter는 `DSLContext`로 조회, insert, update, upsert와 lock을 명시한다. Transaction 경계는 application service 또는 transaction 전용 port가 소유한다.

jOOQ generated type은 persistence infrastructure 안에 가둔다. Domain과 application 계층은 Kotlin domain model, command, port와 read model만 사용한다. Adapter가 DB record와 이 타입들을 변환한다. 이 경계 덕분에 jOOQ를 선택해도 업무 규칙 자체가 SQL 라이브러리에 의존하지 않는다.

Schema 변경 순서는 다음 계약을 따른다.

1. Flyway migration으로 DB 계약을 변경한다.
2. jOOQ generated source를 다시 만든다.
3. Adapter와 mapping을 새 타입에 맞춘다.
4. 실제 PostgreSQL을 사용하는 persistence test로 SQL과 제약을 검증한다.

## 결과와 대가

좋아지는 점:

- join, 정렬, pagination, upsert와 lock이 실행 의도에 가까운 코드로 남는다.
- 존재하지 않는 table·column과 맞지 않는 타입을 build 단계에서 발견하기 쉽다.
- PostgreSQL의 제약, exclusion constraint와 충돌 처리 기능을 직접 사용할 수 있다.
- Domain과 application 계층은 영속성 기술을 모른 채 port 계약을 유지한다.

감수하는 점:

- 단순 CRUD도 SQL 조립과 record mapping을 작성해야 한다.
- Entity 변경 감지, cascade와 lazy loading을 제공하지 않으므로 저장 범위를 명시해야 한다.
- Migration과 generated source의 순서를 지키지 않으면 build가 실패한다.
- 개발자는 SQL 실행 계획, transaction과 PostgreSQL 동작을 이해해야 한다.

## 현재 구현 근거

- Backend build는 Spring jOOQ와 PostgreSQL driver를 사용하고 JPA starter를 포함하지 않는다.
- `compileKotlin` 전에 Flyway migration을 적용한 PostgreSQL에서 jOOQ code generation을 수행한다.
- Architecture test는 production code의 JPA/Hibernate 의존을 금지하고, generated jOOQ type이 상위 계층으로 유출되지 않는지 검사한다.
- 현재 공고, 회사, 계정과 Source Payload persistence adapter는 port 뒤에서 `DSLContext`를 사용한다.
- Persistence integration test는 실제 PostgreSQL의 query, constraint, lock과 upsert 동작을 검증한다.

## 관련 문서

- [jOOQ와 트랜잭션 경계](../architecture/persistence/jooq-and-transaction-boundaries.md)
- [Mate 시스템 개요](../overview/system-overview.md)

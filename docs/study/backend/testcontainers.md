# Testcontainers 작동 원리

## 1. 왜 공부했나

Mate backend는 PostgreSQL을 중심으로 동작한다.

특히 다음 기능은 H2 같은 인메모리 DB로는 제대로 검증하기 어렵다.

- PostgreSQL `jsonb` 컬럼
- Flyway migration
- jOOQ가 생성한 SQL
- unique constraint
- transaction rollback
- batch upsert
- 실제 PostgreSQL dialect

그래서 repository와 persistence 경계는 실제 PostgreSQL에 가까운 환경에서 테스트해야 한다.

여기서 Testcontainers가 등장한다.

## 2. 문제의 출발점

처음 헷갈리는 질문은 보통 이거다.

```text
Testcontainers가 DB를 직접 흉내 내는 건가?
Docker가 없어도 되나?
Spring Boot는 어떻게 테스트용 DB 주소를 알게 되지?
컨테이너는 테스트마다 새로 뜨나?
테스트 끝나면 누가 지우지?
```

결론부터 말하면 Testcontainers는 DB를 흉내 내지 않는다.

실제 Docker container를 띄우고, 테스트 애플리케이션이 그 container에 접속하게 만든다.

## 3. 한 줄 정의

Testcontainers는 테스트 코드에서 Docker API를 호출해 실제 외부 의존성의 container를 띄우고, 테스트 실행 동안 애플리케이션이 그 의존성에 연결되도록 도와주는 Java 테스트 라이브러리다.

## 4. 전체 그림

```mermaid
flowchart LR
    A["JUnit Test"] --> B["Testcontainers Java Library"]
    B --> C["Docker Client"]
    C --> D["Docker Daemon"]
    D --> E["PostgreSQL Container"]

    A --> F["Spring TestContext"]
    F --> G["DataSource / HikariCP"]
    G --> H["PostgreSQL JDBC Driver"]
    H --> E
```

중요한 관계는 이렇다.

- JUnit은 테스트 실행을 시작한다.
- Testcontainers는 Docker daemon에 container 생성 요청을 보낸다.
- Docker daemon은 PostgreSQL image를 기반으로 container를 띄운다.
- Testcontainers는 container의 host/port 정보를 알아낸다.
- Spring은 그 host/port로 datasource를 구성한다.
- 애플리케이션 코드는 평소처럼 JDBC/jOOQ/Flyway를 사용한다.

## 5. 단계별 실행 흐름

가장 단순한 PostgreSQL 통합 테스트 흐름은 다음과 같다.

```mermaid
sequenceDiagram
    participant J as JUnit
    participant TC as Testcontainers
    participant DC as Docker Client
    participant DD as Docker Daemon
    participant PG as PostgreSQL Container
    participant ST as Spring TestContext
    participant APP as Repository Test

    J->>TC: PostgreSQLContainer 정의 확인
    TC->>DC: Docker daemon 연결 확인
    DC->>DD: image 존재 여부 확인
    DD-->>DC: image 없음 또는 있음
    DC->>DD: image pull 필요 시 pull
    TC->>DD: container create
    TC->>DD: container start
    DD->>PG: PostgreSQL process 실행
    TC->>PG: readiness/wait strategy 확인
    PG-->>TC: accepting connections
    TC->>ST: jdbc url, username, password 제공
    ST->>PG: DataSource 연결
    ST->>PG: Flyway migration 실행
    APP->>PG: jOOQ/JDBC query 실행
    J->>TC: 테스트 종료
    TC->>DD: container stop/remove
```

## 6. 로우 레벨 내부 동작

### 6.1 Testcontainers는 Docker daemon과 통신한다

Testcontainers는 Docker를 직접 구현하지 않는다.

내부적으로 Docker Java client를 통해 Docker daemon API를 호출한다.

Mac에서는 보통 Docker Desktop 또는 Colima 같은 런타임이 Docker daemon 역할을 한다.

```text
Testcontainers Java code
  -> Docker client
  -> Docker daemon socket
  -> container create/start/stop
```

Docker daemon이 없으면 container를 만들 수 없다.

그래서 Docker Desktop이 꺼져 있으면 Testcontainers 테스트는 시작 단계에서 실패한다.

### 6.2 image pull

테스트에서 다음처럼 image를 지정한다고 하자.

```java
new PostgreSQLContainer<>("postgres:16-alpine")
```

로컬 Docker image cache에 `postgres:16-alpine`이 없으면 Docker daemon은 registry에서 image를 내려받는다.

이미 image가 있으면 pull 없이 바로 container를 생성한다.

이 때문에 최초 테스트 실행은 느릴 수 있고, 이후 실행은 빨라진다.

### 6.3 container create와 start

Docker image는 읽기 전용 템플릿이고, container는 그 image를 기반으로 실행되는 프로세스 인스턴스다.

PostgreSQL container를 start하면 container 내부에서 PostgreSQL server process가 뜬다.

이 시점에 DB가 즉시 준비되는 것은 아니다. process가 뜬 뒤 초기화, data directory 준비, extension 로딩, port listen까지 시간이 걸린다.

### 6.4 Wait Strategy

Testcontainers는 container를 start했다고 바로 테스트를 진행하지 않는다.

PostgreSQLContainer는 PostgreSQL이 connection을 받을 준비가 됐는지 확인한다.

개념적으로는 다음을 기다린다.

```text
container running
-> PostgreSQL process started
-> port opened
-> JDBC connection succeeds
-> ready
```

이 대기 로직이 없으면 테스트가 너무 빨리 datasource를 만들다가 `Connection refused`가 날 수 있다.

### 6.5 mapped port

container 내부 PostgreSQL은 보통 `5432` 포트를 사용한다.

하지만 host Mac에서도 이미 PostgreSQL이 `5432`를 쓰고 있을 수 있다.

그래서 Testcontainers는 host 쪽 port를 랜덤으로 매핑한다.

예:

```text
host localhost:49157 -> container postgres:5432
```

테스트 코드는 container 내부 포트가 아니라 Testcontainers가 알려준 mapped port로 접속해야 한다.

그래서 JDBC URL은 매번 달라질 수 있다.

```text
jdbc:postgresql://localhost:49157/test
```

이 값을 Spring에 동적으로 주입하는 과정이 중요하다.

### 6.6 Spring은 어떻게 테스트 DB 주소를 아는가

전통적인 방식은 `@DynamicPropertySource`다.

```java
@Testcontainers
@SpringBootTest
class BidNoticeRepositoryTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

흐름은 이렇다.

1. JUnit/Testcontainers가 PostgreSQL container를 시작한다.
2. container가 준비되면 `postgres.getJdbcUrl()`이 실제 mapped port를 포함한 JDBC URL을 반환한다.
3. `@DynamicPropertySource`가 Spring Environment에 datasource 값을 등록한다.
4. Spring Boot가 그 값으로 `DataSource`를 만든다.
5. Flyway, jOOQ, repository가 그 DataSource를 사용한다.

Spring Boot 3.1 이후에는 `@ServiceConnection`을 사용할 수도 있다.

```java
@TestConfiguration(proxyBeanMethods = false)
class TestContainersConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
```

`@ServiceConnection`은 container를 보고 Spring Boot가 datasource 연결 정보를 자동으로 구성하게 해준다.

### 6.7 JDBC Driver와의 관계

Testcontainers가 SQL을 대신 실행하지 않는다.

테스트 코드가 repository를 호출하면 평소와 같은 흐름이 실행된다.

```text
Repository
-> jOOQ DSL
-> SQL 생성
-> DataSource/HikariCP
-> PostgreSQL JDBC Driver
-> TCP socket
-> PostgreSQL container
```

즉 Testcontainers는 DB 서버를 제공할 뿐이고, 애플리케이션의 DB 접근 경로는 운영 코드와 거의 같다.

### 6.8 Ryuk resource reaper

Testcontainers는 테스트가 비정상 종료되더라도 container가 남지 않도록 resource reaper를 사용한다.

일반적으로 `Ryuk`이라는 별도 관리 container가 떠서 Testcontainers가 만든 container에 label을 붙이고, 테스트 세션이 끝나면 관련 container를 정리한다.

개념적으로는 이런 역할이다.

```text
Testcontainers가 만든 container들
  -> 특정 label 부여
Ryuk
  -> 세션 종료 감지
  -> label이 붙은 container 정리
```

그래서 테스트 중 `docker ps`를 보면 PostgreSQL container 외에 Ryuk container가 보일 수 있다.

## 7. 코드 레벨 예시

Mate의 jOOQ repository 통합 테스트는 이런 형태가 될 수 있다.

```java
@Testcontainers
@SpringBootTest
class BidNoticeSourcePayloadRepositoryIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    DSLContext dsl;

    @Test
    void savePayloadWithJsonb() {
        // given
        String requestKey = "nara:list:2026-06-24:1";

        // when
        dsl.insertInto(BID_NOTICE_SOURCE_PAYLOADS)
            .set(BID_NOTICE_SOURCE_PAYLOADS.REQUEST_KEY, requestKey)
            .set(BID_NOTICE_SOURCE_PAYLOADS.PAYLOAD_JSON, JSONB.valueOf("{\"items\":[]}"))
            .execute();

        // then
        int count = dsl.fetchCount(
            BID_NOTICE_SOURCE_PAYLOADS,
            BID_NOTICE_SOURCE_PAYLOADS.REQUEST_KEY.eq(requestKey)
        );
        assertThat(count).isEqualTo(1);
    }
}
```

이 테스트에서 검증하는 것은 단순 Java 로직이 아니다.

실제 PostgreSQL container에 JSONB 값이 들어가고, jOOQ가 생성한 SQL이 실행되며, DB constraint와 dialect가 함께 검증된다.

## 8. 자주 헷갈린 점

### Testcontainers는 mock인가?

아니다.

Mock은 가짜 객체를 만들어 행위를 흉내 낸다.

Testcontainers는 실제 외부 시스템을 container로 띄운다.

### H2보다 항상 좋은가?

항상은 아니다.

H2는 빠르다. 순수 repository 로직이 단순하고 DB dialect 차이가 중요하지 않다면 H2도 쓸 수 있다.

하지만 PostgreSQL JSONB, index, constraint, SQL dialect가 중요하면 Testcontainers가 더 안전하다.

### 테스트마다 container가 새로 뜨는가?

설정에 따라 다르다.

static `@Container`를 쓰면 보통 해당 테스트 클래스 생명주기 동안 하나의 container를 공유한다.

테스트 메서드마다 새 DB 상태가 필요하면 transaction rollback, truncate, schema 재생성 같은 전략을 따로 잡아야 한다.

### container가 떠 있으면 테스트 데이터도 계속 남는가?

container가 살아 있는 동안 DB 데이터는 남아 있다.

따라서 테스트 간 데이터 격리가 필요하다.

Spring `@Transactional` 테스트 rollback, `@Sql`, truncate, unique test data 생성 등을 상황에 맞게 사용해야 한다.

### Docker Desktop이 느리면 테스트도 느린가?

그렇다.

최초 image pull, container start, PostgreSQL readiness 대기 때문에 단위 테스트보다 느리다.

그래서 모든 테스트를 Testcontainers로 돌리는 것이 아니라, DB 실제 동작이 중요한 통합 테스트에 집중해서 사용한다.

## 9. 디버깅 / 확인 방법

### Docker가 실행 중인지 확인

```bash
docker ps
```

Docker daemon에 연결할 수 없으면 Testcontainers는 시작 단계에서 실패한다.

### container가 실제로 뜨는지 확인

테스트 실행 중 다른 터미널에서:

```bash
docker ps
```

PostgreSQL container와 Ryuk container가 보일 수 있다.

### mapped port 확인

테스트 로그에 JDBC URL을 출력하거나, 디버거에서 `postgres.getJdbcUrl()`을 확인한다.

예:

```text
jdbc:postgresql://localhost:49157/test
```

### readiness 문제 확인

에러가 `Connection refused`라면 PostgreSQL이 아직 준비되기 전에 연결했을 가능성이 있다.

PostgreSQLContainer 기본 wait strategy를 쓰는지, container를 직접 커스텀하면서 wait strategy를 깨뜨리지 않았는지 확인한다.

### Flyway migration 문제 확인

container는 정상인데 schema가 없다는 에러가 나면 Flyway가 테스트 context에서 실행됐는지 확인한다.

확인할 설정:

```text
spring.flyway.enabled
spring.datasource.url
spring.jooq.sql-dialect
```

### 테스트 데이터 격리 문제 확인

한 테스트만 실행하면 성공하고 전체 테스트를 돌리면 실패한다면, 이전 테스트가 남긴 데이터 때문일 수 있다.

확인할 것:

- unique key 충돌
- 동일 requestKey 재사용
- 테스트 후 truncate 여부
- `@Transactional` rollback 여부

## 10. Mate 적용

Mate에서는 다음 영역에 Testcontainers가 적합하다.

### Source Payload 저장

검증 대상:

- `payload_json jsonb` 저장/조회
- `request_key` unique constraint
- 상태 enum 문자열 저장
- 실패 item table과 FK 관계

### jOOQ Repository

검증 대상:

- jOOQ DSL이 생성한 SQL이 PostgreSQL에서 실제 실행되는지
- upsert가 기대대로 동작하는지
- batch insert/update가 transaction과 함께 동작하는지

### Flyway Migration

검증 대상:

- 새 migration이 빈 PostgreSQL DB에 처음부터 적용되는지
- column type, index, constraint가 JPA 없이도 정확히 생성되는지

## 11. 면접 답변

"저는 DB 의존성이 중요한 통합 테스트에서 H2 대신 Testcontainers를 사용하려고 했습니다. Testcontainers는 DB를 mock으로 흉내 내는 것이 아니라 Docker daemon을 통해 실제 PostgreSQL container를 띄우고, Spring datasource를 그 container의 mapped port로 동적으로 연결합니다. 그래서 JSONB, constraint, Flyway migration, jOOQ SQL처럼 실제 PostgreSQL dialect가 중요한 부분을 운영 환경에 가깝게 검증할 수 있습니다. 다만 container start 비용이 있으므로 모든 테스트가 아니라 repository와 persistence 경계의 통합 테스트에 집중해서 사용하는 것이 좋다고 봅니다."

## 12. 블로그 글감

제목 후보:

- H2 대신 Testcontainers를 쓰는 이유
- Testcontainers는 DB Mock이 아니다
- Spring Boot 테스트에서 PostgreSQL container가 뜨기까지

핵심 메시지:

- 테스트 신뢰도는 실제 운영 의존성과 얼마나 가까운지에 크게 좌우된다.
- Testcontainers는 느리지만 DB 경계의 거짓 양성(false positive)을 줄여준다.
- H2와 Testcontainers는 경쟁 관계라기보다 테스트 목적에 따라 선택하는 도구다.

## 13. 관련 문서

- [jOOQ와 JDBC Driver](jooq-and-jdbc-driver.md)
- [Source Payload Normalization](../../features/backend/source-payload-normalization.md)

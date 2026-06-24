# jOOQ와 JDBC Driver

## 1. 왜 공부했나

Mate backend는 JPA를 제거하고 jOOQ 중심으로 전환하기로 했다.

이때 jOOQ가 DB 통신을 직접 담당하는지, JDBC Driver와 어떤 관계인지 이해할 필요가 있었다.

## 2. 한 줄 정의

jOOQ는 SQL을 타입 안전하게 작성하고 실행 결과를 매핑하도록 돕는 라이브러리이고, 실제 DB 통신은 JDBC Driver가 담당한다.

## 3. 전체 흐름

```mermaid
flowchart LR
    A["Application"] --> B["jOOQ DSL"]
    B --> C["SQL 생성"]
    C --> D["JDBC API"]
    D --> E["PostgreSQL JDBC Driver"]
    E --> F["TCP 연결"]
    F --> G["PostgreSQL Server"]
```

## 4. 핵심 이해

jOOQ는 ORM이 아니다.

JPA처럼 영속성 컨텍스트, dirty checking, lazy loading을 관리하지 않는다.

jOOQ는 SQL을 코드로 안전하게 만들고 실행 결과를 record나 DTO로 매핑하는 데 집중한다.

## 5. JDBC Driver의 역할

JDBC Driver는 Java 애플리케이션과 DB 서버 사이의 실제 통신 어댑터다.

PostgreSQL Driver는 JDBC API 호출을 PostgreSQL wire protocol에 맞게 변환하고, TCP 연결을 통해 DB 서버와 통신한다.

## 6. Mate 적용

Mate는 다음 이유로 jOOQ가 잘 맞는다.

- 복합키 기반 upsert
- JSONB 원본 payload 저장
- batch insert/update
- 동적 검색 조건
- 실제 PostgreSQL 기능 활용

## 7. 자주 헷갈린 점

jOOQ를 쓴다고 JDBC가 없어지는 것이 아니다.

jOOQ는 JDBC 위에서 동작한다.

Connection Pool은 여전히 HikariCP 같은 DataSource가 담당한다.

## 8. 면접 답변

"jOOQ는 ORM이라기보다 타입 안전한 SQL DSL에 가깝습니다. SQL 생성과 결과 매핑을 도와주지만, 실제 DB 통신은 JDBC Driver가 담당합니다. 저는 Mate 프로젝트에서 JSONB, batch upsert, 복합키 처리가 중요했기 때문에 JPA보다 jOOQ가 적합하다고 판단했습니다."

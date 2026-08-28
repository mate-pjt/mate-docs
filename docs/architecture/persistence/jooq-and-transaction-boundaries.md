# jOOQ와 트랜잭션 경계

## 한 문장 요약

Mate Backend는 SQL을 명시적으로 제어하기 위해 jOOQ를 사용하되, generated type은 persistence 안에 가두고 application에는 업무 의미가 있는 port와 Kotlin 모델만 노출한다. 트랜잭션은 가능한 한 짧게 유지하며, 잠금과 여러 쓰기를 하나로 묶어야 할 때는 persistence가 원자적인 작업 하나를 제공한다.

## 왜 jOOQ를 사용하는가

Mate의 데이터 접근은 단순한 단건 CRUD보다 다음 동작이 중요하다.

- 여러 조건과 테이블을 조합하는 검색, 정렬과 pagination
- 대량 insert와 upsert
- 멱등 요청의 충돌 처리
- `for update`, compare-and-set, lease와 같은 동시성 제어
- PostgreSQL의 제약과 JSON 타입 사용

이 동작에서는 "어떤 객체를 저장하는가"만큼 "어떤 SQL이 어떤 순서로 실행되는가"가 제품 계약이다. jOOQ는 migration에서 생성한 table·column 타입으로 SQL을 작성하게 해, 실행 의도와 schema 의존성을 코드에 드러낸다.

jOOQ가 업무 모델을 대신하는 것은 아니다. SQL을 명시적으로 작성할 수 있게 하는 도구이며, 도메인 규칙과 유스케이스 경계는 별도의 Kotlin 타입과 port로 유지한다.

## 서로 다른 모델을 구분한다

같은 데이터를 표현하더라도 각 모델은 바뀌는 이유가 다르다.

| 모델 | 소유 경계 | 목적 | 밖으로 노출해도 되는가 |
|---|---|---|---|
| jOOQ generated table·record | persistence infrastructure | 실제 table, column, DB 타입으로 SQL을 읽고 쓴다 | 아니요 |
| Domain model | domain | 업무 개념, 불변식과 행위를 표현한다 | application에서 사용 가능 |
| Application command·result | application use case | 유스케이스 입력과 실행 결과를 표현한다 | input/output adapter가 사용 가능 |
| Application read model | application output port | 특정 조회가 필요한 모양으로 projection한 결과를 표현한다 | application에서 사용 가능 |
| HTTP request·response DTO | web adapter | 외부 API 계약과 직렬화 형식을 표현한다 | web 경계에서만 사용 |

Generated record는 schema와 함께 바뀌는 mutable DB I/O 타입이다. 이를 domain이나 controller로 반환하면 column 추가·nullable 변경이 상위 계층까지 전파되고, 업무 의미보다 table 모양이 API를 결정하게 된다.

Domain model은 "하나의 row"와 같은 말이 아니다. 규칙을 수행하기 위해 완전한 업무 개념이 필요할 때 사용한다. 반대로 목록, 통계, 관리자 화면처럼 조회 목적에 맞춘 일부 column과 join 결과만 필요하면 application read model이 더 정확하다. 화면용 조회를 억지로 domain aggregate로 복원하지 않는다.

```text
쓰기: application command -> output port -> jOOQ SQL/record
조회: jOOQ Record 또는 projection -> domain model 또는 application read model
응답: application result -> web response DTO
```

변환은 경계를 소유한 adapter가 담당한다. Generated type을 import할 수 있는 곳도 persistence package와 그 테스트로 제한한다.

## `DSLContext`를 읽는 법

Spring이 주입한 `DSLContext`는 일반 SQL 실행의 진입점이다.

```kotlin
class ExamplePersistenceAdapter(
    private val dsl: DSLContext,
)
```

단일 statement나 이미 application transaction에 참여하는 adapter는 주입받은 `dsl`로 SQL을 실행할 수 있다. 하지만 행을 잠근 뒤 판정하고 여러 table을 갱신하는 작업처럼 persistence 자체가 원자성을 보장해야 하면 transaction callback을 명시한다.

```kotlin
return dsl.transactionResult { configuration ->
    val tx = DSL.using(configuration)

    val current = tx.selectFrom(TASKS).where(TASKS.ID.eq(id)).forUpdate().fetchOne()
        ?: return@transactionResult UpdateOutcome.NotFound

    tx.update(TASKS).set(TASKS.STATUS, "DONE").where(TASKS.ID.eq(id)).execute()
    UpdateOutcome.Updated
}
```

여기서 세 이름의 역할이 다르다.

- `dsl`: adapter에 주입된 일반 진입점
- `transactionResult`: callback 전체를 commit 또는 rollback하고 결과 값을 반환하는 jOOQ transaction API
- `tx`: callback의 `configuration`으로 만든 transaction-scoped `DSLContext`

Transaction callback 안의 모든 helper와 SQL에는 `tx`를 전달한다. 그 안에서 실수로 바깥 `dsl`을 사용하면 같은 connection과 transaction에 참여한다는 의도가 코드에서 사라지고, 구성 방식에 따라 원자성 가정이 깨질 수 있다.

예상 가능한 업무 충돌은 `NotFound`, `Conflict`, `AlreadyApplied` 같은 outcome으로 반환할 수 있다. 예상하지 못한 DB 오류는 callback 밖으로 전파해 rollback되게 한 뒤 persistence 예외로 변환한다. 일부 쓰기 뒤 예외를 삼키고 정상 outcome을 반환하면 부분 변경이 commit될 수 있으므로 피한다.

## Application orchestration과 persistence atomic primitive

Application service는 사용자의 목적을 완성하는 순서를 보여준다.

- 권한과 입력 정책을 확인한다.
- 여러 port를 어떤 순서로 호출할지 결정한다.
- 외부 API, 객체 저장소, parser 같은 비-DB 작업을 조율한다.
- persistence outcome을 use case result나 오류로 해석한다.

Persistence adapter는 DB가 한 번에 보장해야 하는 최소 작업을 제공한다.

- row를 잠근 뒤 현재 상태를 확인하고 전이한다.
- 멱등 키를 확인하고 생성하거나 기존 결과를 반환한다.
- parent와 child row를 함께 만들거나 함께 취소한다.
- lease owner와 만료 시각을 확인한 뒤 compare-and-set한다.

Application이 이 SQL 단계를 여러 port 호출로 잘게 나누면 호출 사이에 다른 transaction이 끼어들 수 있다. 반대로 persistence가 HTTP 호출이나 전체 사용자 흐름까지 소유하면 DB 기술 경계가 유스케이스를 삼킨다. 기준은 "업무 전체"가 아니라 "DB 불변식을 지키기 위해 분리할 수 없는 최소 단위"다.

여러 DB port를 하나의 유스케이스 transaction으로 묶는 편이 더 명확한 경우에는 application transaction을 사용할 수 있다. 이때도 외부 I/O가 없고, port의 숨은 독립 transaction과 충돌하지 않으며, 잠금 순서와 rollback 계약이 한눈에 보여야 한다. 동시성 규칙이 SQL 잠금·제약에 강하게 의존하면 transaction 전용 port 하나로 캡슐화하는 편이 안전하다.

## 트랜잭션은 짧게 유지한다

좋은 트랜잭션은 보통 다음 모양이다.

```text
begin
-> 필요한 row 조회·잠금
-> 현재 상태와 불변식 확인
-> 최소한의 insert/update/delete
-> application이 이해할 outcome으로 변환
commit
```

다음 작업은 transaction 밖에서 수행한다.

- 외부 HTTP API 호출
- 객체 저장소 upload, download와 메타데이터 확인
- 메일과 webhook 발송
- 긴 JSON parsing, OCR, AI 처리와 대량 계산
- backoff, polling과 사용자 입력 대기

긴 작업은 `준비 상태 저장 -> 외부 작업 -> 성공/실패 상태 저장`처럼 나눈다. 각 상태 변경은 짧고 멱등한 primitive여야 한다. 작업 소유권이 필요하면 lease와 fencing token을 DB transaction 안에서 확인하고, 외부 작업 중에는 DB transaction을 열어 두지 않는다.

짧은 transaction은 단순한 성능 취향이 아니다. 잠금 대기, connection pool 고갈, deadlock 범위, 재시도 비용과 장애 시 rollback 범위를 줄이는 안전 경계다.

## Schema 변경과 검증

관계형 DB 변경은 다음 순서를 따른다.

1. Flyway migration으로 schema와 제약을 변경한다.
2. jOOQ generated source를 새 schema에서 다시 만든다.
3. Persistence adapter와 mapper를 generated type에 맞춘다.
4. 실제 PostgreSQL을 사용하는 persistence test로 SQL, 제약, rollback과 동시성을 검증한다.

Mock만으로는 PostgreSQL constraint, lock, isolation, `returning`, upsert 동작을 증명할 수 없다. Domain과 application 분기는 빠른 단위 테스트로 확인하고, DB가 보장하는 계약은 실제 DB 통합 테스트로 확인한다.

## 리뷰 체크리스트

- Generated jOOQ type이 domain, application, controller 또는 public port에 노출되지 않았는가?
- 조회 결과가 업무 객체라면 domain model, 조회 목적 projection이라면 application read model로 명확히 변환됐는가?
- Transaction callback 안의 모든 SQL과 helper가 `tx`를 사용하는가?
- 원자성이 필요한 잠금·판정·쓰기가 하나의 persistence primitive에 들어 있는가?
- 외부 I/O나 긴 계산이 DB transaction 안에 들어 있지 않은가?
- 예상 충돌과 예기치 않은 DB 실패가 구분되고, 실패 시 rollback되는가?
- 같은 자원의 잠금 순서와 멱등·재시도 결과가 정의되어 있는가?
- Migration, generated source, adapter와 PostgreSQL 통합 테스트가 함께 갱신됐는가?

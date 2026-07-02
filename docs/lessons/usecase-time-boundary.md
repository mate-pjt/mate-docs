# Use Case 시간 경계 원칙

## 문제 상황

backend에서 jOOQ persistence adapter를 구현할 때 `Clock`을 adapter에 주입해 `created_at`, `updated_at`, `deleted_at` 같은 저장 시각을 만들기 쉽다.

처음에는 자연스러워 보인다. DB에 저장하는 값이고, adapter가 SQL을 만들기 때문이다.

하지만 Mate의 backend 구조에서는 application service가 use case의 시작과 끝을 대표한다. 따라서 "이번 저장 작업이 언제 발생했는가"라는 판단은 persistence adapter보다 application service에 더 가깝다.

## 왜 헷갈리는가

시간 값에는 두 종류가 섞여 있다.

| 구분 | 예시 | 책임 위치 |
|---|---|---|
| use case 실행 시각 | `created_at`, `updated_at`, `deleted_at`, 처리 완료 시각 | application service |
| 외부 원천이 제공한 업무 시각 | 나라장터 등록 일시, 변경 일시, 공고 시작/마감 일시 | application service에서 의미를 확정하고 persistence command로 전달 |

adapter가 `Clock`을 직접 들고 있으면 다음 문제가 생긴다.

- 저장 시각이 use case 경계 밖에서 결정된다.
- service와 adapter가 각각 시간을 만들 수 있어 한 작업 안의 시간이 갈라질 수 있다.
- 테스트에서 adapter마다 Clock bean을 별도로 덮어써야 한다.
- 시간이 필요한 이유가 업무 흐름인지 DB 구현 세부사항인지 흐려진다.

## 최종 원칙

Mate backend에서는 기본적으로 application service가 use case 실행 시각을 결정한다.

```text
Application Service
-> Clock으로 savedAt 생성
-> output port command 또는 parameter로 savedAt 전달
-> Persistence Adapter는 받은 시각을 DB에 저장
```

persistence adapter는 현재 시각을 직접 만들지 않는다.

예외는 DB 자체 기능을 명시적으로 사용하기로 한 경우다. 예를 들어 모든 row의 audit timestamp를 database default나 trigger로 통일하기로 한 테이블은 adapter가 시간을 만들지 않고 DB에 맡길 수 있다. 이 경우에도 "DB가 시간을 만든다"는 정책을 schema와 문서에 명확히 남긴다.

## 코드 예시

좋은 방향:

```kotlin
@Service
@Transactional(readOnly = true)
class IndustryMasterService(
    private val industryMasterPort: IndustryMasterPort,
    private val clock: Clock,
) {
    @Transactional
    fun upsertAll(commands: List<IndustryMasterUpsertCommand>): IndustryMasterUpsertResult {
        val savedAt = OffsetDateTime.now(clock)

        return industryMasterPort.saveAll(
            commands = commands.map { it.toSaveCommand(clock.zone) },
            savedAt = savedAt,
        ).toUpsertResult()
    }
}
```

adapter는 받은 값을 저장만 한다.

```kotlin
class IndustryMasterPersistenceAdapter(
    private val dsl: DSLContext,
) : IndustryMasterPort {
    override fun saveAll(
        commands: List<IndustryMasterSaveCommand>,
        savedAt: OffsetDateTime,
    ): IndustryMasterSaveResult {
        // savedAt을 created_at, updated_at, deleted_at에 사용한다.
    }
}
```

피해야 할 방향:

```kotlin
class IndustryMasterPersistenceAdapter(
    private val dsl: DSLContext,
    private val clock: Clock,
) {
    fun saveAll(commands: List<IndustryMasterSaveCommand>) {
        val savedAt = OffsetDateTime.now(clock)
    }
}
```

## 체크리스트

새 persistence adapter를 만들 때 확인한다.

- `Clock`이 adapter에 들어가 있지 않은가?
- `OffsetDateTime.now(clock)`, `LocalDateTime.now(clock)`이 adapter 안에 있지 않은가?
- 한 use case에서 여러 table을 저장한다면 같은 `savedAt`을 공유하는가?
- 외부 원천 일시는 application command에서 의미를 확정하고 persistence command로 넘기는가?
- DB default나 trigger로 시간을 만들기로 했다면 schema와 문서에 그 정책이 남아 있는가?

## 기억할 문장

Use case의 시간은 application service가 결정한다. Persistence adapter는 시간을 판단하지 않고, 받은 시간을 저장한다.

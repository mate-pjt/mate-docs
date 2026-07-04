# Service와 Mapper 확장 함수 경계

## 문제 상황

Kotlin 확장 함수는 변환 코드를 짧게 만들기 좋다. 그래서 DTO를 command로 바꾸거나, parser item을 upsert command로 바꾸는 코드가 자연스럽게 `toCommand()`, `toResult()`, `toResponse()` 형태로 늘어난다.

문제는 이 확장 함수들이 application service 파일 안에 계속 쌓일 때 생긴다. service는 원래 유스케이스의 흐름을 읽는 자리인데, 필드 복사와 타입 변환 코드가 아래쪽을 대부분 차지하면 비즈니스 흐름보다 변환 코드가 먼저 보인다.

MAT-23 업종 마스터 원문 ingest 리팩터링에서도 같은 문제가 반복됐다. `IndustrySourcePayloadIngestionService`가 원문 저장, parser 호출, 정규화 upsert, 처리 결과 저장이라는 흐름을 보여줘야 하는데, service 파일 내부에 private extension mapper들이 같이 들어가면서 orchestration 책임과 mapping 책임이 섞였다.

## 왜 헷갈렸나

확장 함수 자체가 나쁜 것은 아니다. 오히려 Kotlin에서는 변환 코드를 읽기 좋게 만드는 좋은 도구다.

헷갈린 지점은 “확장 함수로 작성한다”와 “service 파일 안에 둔다”를 같은 결정처럼 본 것이다.

확장 함수는 문법 선택이고, 파일 위치는 책임 경계 선택이다. 변환 로직이 service의 의사결정에 직접 속하지 않는다면 service 파일 밖으로 빼는 편이 낫다.

## 원칙

Application service는 유스케이스의 진행 순서를 보여주는 곳이다.

- 어떤 port를 호출하는지
- 어떤 정책 분기를 타는지
- 어떤 실패를 저장하고 어떤 예외를 다시 던지는지
- 어떤 트랜잭션 경계를 기대하는지

이런 흐름이 service의 주인공이어야 한다.

반대로 아래 코드는 mapping 책임이다.

- request DTO를 command로 바꾸는 코드
- parser item을 persistence/use case command로 바꾸는 코드
- application result를 response DTO로 바꾸는 코드
- jOOQ record를 application result로 바꾸는 코드
- JSON field를 세어 count를 만드는 단순 변환 코드

이런 코드는 확장 함수로 작성해도 되지만, service 파일에 오래 머물게 하지 않는다.

## 권장 구조

Service와 같은 패키지에 mapper 파일을 둔다.

```text
application/service/industry/sourcepayload/
├── IndustrySourcePayloadIngestionService.kt
└── IndustrySourcePayloadIngestionMapper.kt
```

`IndustrySourcePayloadIngestionService.kt`는 흐름만 남긴다.

```kotlin
val sourcePayload = sourcePayloadPort.insertIfAbsent(command.toInsertCommand(clock.zone))
val parseResult = parser.parse(command.payloadJson)
val upsertResult = industryMasterUseCase.upsertAll(parseResult.parsedItems.map { it.toUpsertCommand() })
```

`IndustrySourcePayloadIngestionMapper.kt`는 변환을 모은다.

```kotlin
internal fun IndustrySourcePayloadIngestCommand.toInsertCommand(zoneId: ZoneId): IndustrySourcePayloadInsertCommand =
    IndustrySourcePayloadInsertCommand(...)

internal fun NaraIndustryMasterParsedItem.toUpsertCommand(): IndustryMasterUpsertCommand =
    IndustryMasterUpsertCommand(...)
```

핵심은 mapper를 Spring bean으로 만들 필요가 없다는 점이다. 상태가 없고 단순 변환만 한다면 top-level extension function으로 충분하다. 의존성 주입이 필요한 mapper라면 그때 class/component를 고려한다.

## 예외적으로 service에 남겨도 되는 경우

아주 작은 private helper는 service에 남길 수 있다.

- service 내부 정책을 설명하는 조건문
- 한두 줄짜리 guard clause
- 외부로 분리하면 오히려 흐름이 끊기는 실패 처리

하지만 필드 복사 중심의 `toXxx()` 변환 함수가 2개 이상 생기면 mapper 파일 분리를 먼저 고려한다.

## Controller DTO 변환은 다르게 본다

Web request/response DTO 변환은 DTO 파일 안에 둘 수 있다.

예를 들어 `IndustrySourcePayloadIngestRequest.toCommand()`처럼 HTTP request shape을 application command로 바꾸는 함수는 request DTO 파일에 있어도 읽기 좋다. 이 경우 controller가 얇아지고, DTO의 외부 입력 의미도 한곳에서 이해된다.

다만 application service 내부에서 여러 도메인 command/result를 조립하는 변환은 service 전용 mapper 파일로 분리한다.

## 재발 방지 체크리스트

서비스 파일을 만들거나 수정할 때 다음을 확인한다.

- service 파일의 주된 내용이 “처리 흐름”인지 확인한다.
- `toCommand`, `toResult`, `toResponse`, `toInsertCommand`, `toUpsertCommand` 같은 변환 함수가 service 내부에 2개 이상 있는지 확인한다.
- 변환 함수가 필드 복사 중심이면 같은 패키지의 `*Mapper.kt`로 분리한다.
- mapper가 상태를 갖지 않으면 Spring bean으로 만들지 말고 top-level extension function을 우선 사용한다.
- service에 남기는 private helper는 정책 판단이나 실패 처리처럼 흐름 이해에 직접 도움 되는 코드로 제한한다.

## 최종 원칙

확장 함수는 써도 된다. 하지만 service 파일은 확장 함수 보관소가 아니다.

Service는 유스케이스의 이야기를 보여주고, mapper 파일은 타입 변환의 세부사항을 맡는다.

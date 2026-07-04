# Test Workflow Matrix Guide

이 문서는 test workflow가 테스트 매트릭스를 작성할 때만 참고하는 상세 기준이다. 일반 preflight에서는 읽지 않는다.

## 기본 원칙

테스트 매트릭스는 production 코드와 실제 diff를 직접 분석해서 만든다. 구현자의 완료 기록이나 Linear issue 설명은 범위 확인용 힌트일 뿐, 테스트 설계의 정답이 아니다.

항상 포함할 정보:

- 기능/도메인
- 레이어: Entity, Repository, Service, Controller, Scheduler, Client 등
- 테스트 타입: 단위, 통합, 회귀
- 기존 테스트 존재 여부
- 테스트가 필요한 이유
- 검증 시나리오
- 예상 테스트 파일

단위 테스트와 통합 테스트는 분리해서 계획한다. 해당 레이어가 아직 없거나 테스트 대상이 아니면 그 이유를 명시한다.

## 시나리오 도출 기준

Happy Path만 나열하지 않는다. 실제 회귀를 잡을 수 있는 조건을 우선한다.

우선 검토할 엣지 케이스:

- 예외와 실패 응답
- 경계값
- null, empty, blank
- 중복 요청과 멱등성
- DB unique/check/foreign key 제약
- enum 변환
- JSON 변환
- 시간, 타임존, Clock
- validation
- authorization/security
- 외부 의존성 실패
- transaction 경계

테스트 수는 부족한 것보다 많은 편을 우선하되, 같은 동작을 이름만 바꿔 반복하지 않는다.

## 작성 순서

기능 카테고리마다 아래 순서를 사용한다.

1. production 코드
2. 코드 역할 설명
3. 1단 기능 검증 매트릭스
4. 2단 테스트 실행 매트릭스
5. 기존 테스트 재사용
6. 제외 및 후속 테스트
7. 논리 slice와 검증 명령

production 코드는 테스트 대상의 핵심 분기나 정책만 5~15줄 이내로 인용한다. 가능하면 파일과 시작 line을 함께 표시한다.

코드 아래에는 다음을 설명한다.

1. 이 코드가 어떤 기능을 수행하는지
2. 기존 테스트가 어디까지 검증하는지
3. 아직 검증되지 않았거나 부정확한 부분이 무엇인지

## 1단 기능 검증 매트릭스

코드에 어떤 기능이 있고, 왜 테스트해야 하며, 현재 무엇이 부족한지 설명한다.

```text
기능 카테고리 | 코드가 하는 일 | 기능 테스트가 필요한 이유 | 기존 검증 | 부족한 부분 | 위험도
```

## 2단 테스트 실행 매트릭스

해당 기능을 어떤 상황과 검증 포인트로 테스트할지 설명한다.

```text
기능 카테고리 | 테스트 이름과 설명 | 상태 | 유형 | 테스트 시나리오 | 이 테스트가 필요한 이유 | 실패 시 의미
```

작성 규칙:

- 모든 행에 1단의 기능 카테고리 전체 이름을 반복해서 적는다.
- `상태`는 `기존 유지`, `기존 보강`, `신규` 중 하나를 사용한다.
- `유형`은 `단위`, `통합`, `회귀` 중 하나를 사용한다.
- `테스트 시나리오`는 하나의 셀 안에서 사전 조건 -> 실행 -> 검증 순서로 작성한다.
- `Given/When/Then`을 별도 열로 나누지 않는다.
- `false->true`, `id 동일`, `row 1개`처럼 대상이 없는 표현은 피한다.
- `첫 번째 응답의 duplicate=false`, `두 응답의 id가 동일`, `해당 requestKey의 DB row가 1개`처럼 정확히 쓴다.

## 예시

**카테고리: requestKey 기반 중복 저장 방지**

**검증 대상 production 코드 (`NaraSourcePayloadIngestionService.kt:30`)**

```kotlin
repository.findByRequestKey(request.requestKey)?.let { existing ->
    return existing.toResponse(duplicate = true)
}

val saved = repository.saveAndFlush(payload)
return saved.toResponse(duplicate = false)
```

이 코드는 기존 `requestKey`가 있으면 저장을 생략하고, 없으면 새 payload를 저장하는 멱등 처리다. 단위 테스트는 duplicate 응답을 확인하지만 저장 미호출과 실제 DB row 개수는 별도 검증이 필요하다.

**1단: 기능 검증 매트릭스**

| 기능 카테고리 | 코드가 하는 일 | 기능 테스트가 필요한 이유 | 기존 검증 | 부족한 부분 | 위험도 |
|---|---|---|---|---|---:|
| requestKey 기반 중복 저장 방지 | 동일한 requestKey의 payload가 있으면 INSERT하지 않고 기존 payload 정보를 `duplicate=true`로 반환한다. | 동일한 Airflow 수집 요청이 여러 번 전달돼도 원본 payload는 한 번만 저장되어야 한다. | Mock으로 기존 payload 조회와 duplicate 응답을 검증한다. | 저장 미호출, 실제 DB row 개수, 최초 JSON 불변성 검증이 부족하다. | P0 |

**2단: 테스트 실행 매트릭스**

| 기능 카테고리 | 테스트 이름과 설명 | 상태 | 유형 | 테스트 시나리오 | 이 테스트가 필요한 이유 | 실패 시 의미 |
|---|---|---|---|---|---|---|
| requestKey 기반 중복 저장 방지 | **DB에 동일한 requestKey의 payload가 있으면 INSERT하지 않는다**<br>이미 저장된 요청을 다시 보내면 기존 payload를 반환하고 저장 로직을 실행하지 않는지 검증한다. | 기존 보강 | 단위 | 사전 조건: repository가 요청과 동일한 requestKey의 Entity를 반환한다.<br>실행: `service.ingest(request)`를 호출한다.<br>검증: 응답의 `duplicate=true`이고 저장 메서드는 호출되지 않는다. | 중복 요청을 감지한 뒤에도 INSERT를 실행하면 DB 제약 예외나 불필요한 write가 발생할 수 있다. | 동일한 원본 payload가 여러 row로 저장되거나 중복 요청이 오류로 처리될 수 있다. |

## 마무리

상세 매트릭스 뒤에는 기존 테스트 재사용 목록, 이번 범위의 제외/후속 테스트, 논리 slice와 검증 명령을 제공한다.

마지막에는 유저에게 "이 시나리오대로 테스트를 작성할까요? 누락된 엣지 케이스가 있나요?"라고 묻고 승인을 받는다.

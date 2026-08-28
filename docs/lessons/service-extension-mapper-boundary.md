# Service orchestration과 mapper 경계

## 문제 상황

Application service 파일에 `toCommand()`, `toResult()`, `toResponse()` 같은 Kotlin 확장 함수와 필드 복사 코드가 계속 쌓인다. Service의 핵심인 유스케이스 순서보다 mapping 세부사항이 더 많은 공간을 차지한다.

## 영향

- Port 호출 순서, 정책 분기, 실패 처리와 transaction 기대를 읽기 어렵다.
- DTO, application, domain, persistence 경계가 섞여 작은 타입 변경도 service 수정으로 번진다.
- 변환 테스트와 유스케이스 테스트가 한 파일과 책임에 결합된다.
- 상태 없는 단순 mapper를 불필요한 Spring bean으로 만들기 쉽다.

## 근본 원인

확장 함수라는 문법 선택과 함수가 속할 책임 경계를 같은 결정으로 보기 때문이다. `source.toTarget()`이 읽기 좋다는 사실은 그 함수가 application service 안에 있어야 한다는 뜻이 아니다.

Service가 소유하는 것은 유스케이스의 의사결정과 진행 순서다. 필드 복사, 형식 변환, persistence record projection은 타입 경계를 소유한 adapter나 mapper의 책임이다.

## 찾는 법

1. Service의 public method를 읽을 때 port 호출과 정책 분기보다 변환 코드가 먼저 보이는지 확인한다.
2. Service 파일의 `toXxx`, constructor 호출과 반복적인 field assignment를 찾는다.
3. 변환 함수가 service의 private state나 업무 판단 없이 source 값만 target으로 옮기는지 확인한다.
4. Generated record나 HTTP DTO가 application service까지 들어왔는지 import 경계를 확인한다.
5. Mapping 변경 때문에 orchestration 테스트까지 대량 수정되는지 확인한다.

## 재발 방지

- Application service에는 port 호출 순서, 정책 분기, 실패 해석과 transaction 경계를 남긴다.
- 상태 없는 application 내부 변환은 같은 feature package의 `*Mapper.kt`에 top-level `internal` 함수로 둘 수 있다.
- HTTP request·response 변환은 input adapter가, jOOQ record와 read model/domain 변환은 persistence adapter가 소유한다.
- Mapper가 외부 조회나 정책 판단을 시작하게 하지 않는다. 그런 동작은 service와 port로 드러낸다.
- 의존성이나 상태가 없는 mapper를 습관적으로 Spring component로 만들지 않는다. Locale, policy, resolver 같은 실제 의존성이 생길 때 class 도입을 검토한다.
- 아주 작은 private helper가 service 흐름을 더 잘 설명하면 남겨도 된다. 파일 분리 자체보다 service가 유스케이스의 이야기를 명확히 보여주는지가 기준이다.

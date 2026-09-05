# Kotlin compiler daemon과 Gradle JVM의 메모리 경계

## 문제 상황

Kotlin compile이 `Java heap space` 또는 daemon 종료로 실패한다. Gradle JVM heap을 늘렸는데도 같은 실패가 반복되어 코드 오류, 머신 전체 메모리 부족, compiler daemon 부족을 구분하기 어렵다.

## 영향

- 정상적인 production 변경이 환경 문제로 컴파일되지 않는다.
- 원인과 관계없는 소스 코드를 반복 수정하게 된다.
- 개인의 일회성 큰 heap에서만 통과하고 CI와 기본 검증 명령에서는 재현되지 않는다.

## 근본 원인

Gradle build process와 Kotlin compiler daemon은 서로 다른 JVM일 수 있다.

```text
Gradle JVM
├─ task graph, plugin과 code generation
└─ Kotlin compiler daemon에 compile 요청
   └─ Kotlin source와 generated source compile
```

`org.gradle.jvmargs`는 Gradle JVM을 조정하지만 별도 Kotlin daemon의 heap을 자동으로 늘린다고 가정할 수 없다. 반대로 `kotlin.daemon.jvmargs`는 compiler process를 대상으로 한다. jOOQ 같은 generated source가 커지면 application source가 조금만 변해도 compiler의 peak memory가 기존 임계값을 넘을 수 있다.

동시에 여러 build가 실행되면 JVM별 설정이 충분해도 머신 전체 메모리와 Docker 자원 경합으로 비슷한 증상이 나타날 수 있다.

## 찾는 법

1. 로그에서 실패 주체가 Gradle daemon, Kotlin daemon, test JVM 중 무엇인지 확인한다.
2. 실패가 `compileKotlin` 전 code generation인지 실제 Kotlin compile인지 task 경계를 확인한다.
3. 프로젝트의 `org.gradle.jvmargs`와 `kotlin.daemon.jvmargs`를 각각 확인한다.
4. 다른 Gradle과 Testcontainers 실행을 직렬화한 뒤 같은 clean compile을 재현한다.
5. Kotlin daemon property만 한 단계씩 바꾸어 통과 임계값과 여유를 측정한다. Gradle heap만 바꾼 실행을 Kotlin heap 실험으로 기록하지 않는다.

## 재발 방지

- 기본 Kotlin daemon heap은 현재 source와 generated source를 clean compile하고도 여유가 남는 측정값으로 정한다.
- 개발자 기본값과 CI override의 차이를 문서화하고, 둘 다 정기적으로 검증한다.
- Build는 저장소가 정한 공통 wrapper와 직렬화 규칙으로 실행해 cross-process 경합을 제거한다.
- OOM이 생기면 실제 부족한 JVM을 먼저 식별하고, heap·generated source 증가·compiler regression·비정상 타입 추론을 순서대로 분리한다.
- Heap 상향은 무제한 해결책이 아니다. 지속해서 증가하면 생성 범위, compiler version, 큰 타입 추론 표현식과 build 구조를 함께 점검한다.

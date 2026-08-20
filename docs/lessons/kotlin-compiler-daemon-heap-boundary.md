# Kotlin compiler daemon과 Gradle JVM의 메모리 경계

## Problem

Backend `clean compileKotlin`이 기존에는 통과했지만 코드와 jOOQ 생성 모델이 늘어난 뒤 `Java heap space`로 반복 실패했다. Gradle JVM에 3GB를 준 실행도 실패해 코드의 비정상 타입 추론이나 머신 전체 메모리 문제로 오해하기 쉬웠다.

## Impact

- 정상적인 production 변경이 컴파일 환경 문제로 중단된다.
- 같은 코드를 여러 방식으로 고치면서 workflow 복구 회차와 시간이 낭비된다.
- 일회성 큰 heap으로만 통과시키면 저장소의 기본 검증 명령이 재현되지 않는다.

## Evidence

- 기존 설정: `kotlin.daemon.jvmargs=-Xmx1024m`
- 실패 로그는 `:compileKotlin`의 Kotlin daemon에서 `OutOfMemoryError`를 기록했다.
- Gradle daemon에 `-Xmx3g`를 준 실행에서도 Kotlin daemon은 프로젝트의 1GB 설정을 계속 사용했다.
- 실제 Kotlin daemon override인 `-Pkotlin.daemon.jvmargs=-Xmx3072m`에서는 clean compile이 통과했다.
- `-Pkotlin.daemon.jvmargs=-Xmx2048m`에서도 clean compile이 통과했다.
- 같은 실행에서 Flyway V1~V72와 jOOQ 생성은 먼저 정상 완료됐다.

## Root Cause

Gradle build process와 Kotlin compiler daemon은 별도 JVM이다.

```text
Gradle JVM
├─ task graph와 jOOQ codegen 실행
└─ Kotlin compiler daemon에 compile 요청
   └─ Kotlin source + 생성된 jOOQ source compile
```

Gradle JVM heap을 늘리는 옵션은 Kotlin compiler daemon heap을 자동으로 늘리지 않는다. 이번 실패는 애플리케이션 런타임 누수나 V72 SQL 실패가 아니라, 성장한 Kotlin source와 생성된 jOOQ source가 기존 1GB compiler heap의 peak를 넘은 것이다.

기존 코드가 1GB에서 통과했다는 사실과 현재 코드가 1GB에서 실패한다는 사실은 모순되지 않는다. heap 한도는 연속적인 여유가 아니라 넘는 순간 실패하는 임계값이다.

## Detection

1. `:compileKotlin`과 Kotlin daemon 오류인지, Gradle daemon 자체 오류인지 로그에서 구분한다.
2. Flyway와 jOOQ codegen 완료 여부를 별도로 확인한다.
3. 다른 Gradle JVM이 실행 중이지 않은 상태에서 clean compile을 재현한다.
4. Kotlin heap 실험은 다음처럼 project property를 직접 override한다.

```bash
.agents/bin/gradle-safe clean compileKotlin --no-daemon --max-workers=1 \
  -Pkotlin.daemon.jvmargs=-Xmx2048m
```

`org.gradle.jvmargs`만 바꾼 실행을 Kotlin compiler heap 실험으로 기록하지 않는다.

## Prevention

- Backend 기본 Kotlin daemon heap은 검증된 2GB를 사용한다.
- Inspect full QC는 기존처럼 4GB override를 사용해 clean build의 변동 여유를 둔다.
- OOM이 발생하면 코드를 추측으로 반복 수정하기 전에 실제 어느 JVM이 부족한지 확인한다.
- heap을 올려도 실패하면 그때 특정 파일의 타입 추론, 생성 코드 증가, compiler regression을 분리한다.
- Gradle/Testcontainers 실행은 공통 lock wrapper로 직렬화해 머신 전체 메모리 경합을 함께 제거한다.

## Escalation

- Status: rule
- Trigger: 동일한 `compileKotlin` OOM이 두 번 이상 발생하거나 기본 2GB에서 clean compile 실패
- Owner surface: Backend `gradle.properties`, Gradle workflow, Kotlin/jOOQ persistence code
- Validation: 기본 설정 clean compile과 Inspect 4GB full QC

## Related

- Linear: MAT-110
- Architecture: `docs/architecture/backend-jooq.md`

# Testcontainers와 여러 Gradle JVM의 Docker 자원 경합

## Problem

서로 다른 대화창이나 worktree에서 Backend 테스트를 동시에 실행하면 PostgreSQL 컨테이너가 10개 이상 보이면서 일부가 `Created` 상태에 머물고 readiness 대기가 실패했다. 각 Gradle 명령은 `maxParallelForks=1`이므로 안전하다고 오해하기 쉬웠다.

## Impact

- 전체 테스트가 40분 이상 진행되지 않거나 `ContainerLaunchException`으로 실패한다.
- 정상 production 코드가 환경 실패로 오판된다.
- 실행 중인 컨테이너를 고아 자원으로 오인해 삭제하면 다른 테스트가 연쇄 실패한다.

## Evidence

- Backend 테스트는 `spring.test.context.cache.maxSize=8`을 사용한다.
- `TestcontainersConfiguration`은 Spring ApplicationContext마다 PostgreSQL container bean을 만든다.
- Spring 공식 문서상 container bean은 application context마다 한 번 생성되고, 해당 cached context가 종료될 때까지 유지된다.
- 저장소에는 해당 설정을 import하는 테스트가 많고, migration 전용 static PostgreSQL container도 별도로 존재한다.
- `maxParallelForks=1`은 한 Gradle test JVM 내부만 직렬화한다. 별도 대화창의 Gradle JVM과 Docker daemon은 공유한다.

한 Gradle JVM에서도 다음 상태는 가능하다.

```text
cached Spring contexts  최대 8개 PostgreSQL
migration test          현재 class의 PostgreSQL 1개
Ryuk                    Testcontainers session 정리용 1개
jOOQ codegen            compile 단계의 일시 PostgreSQL 1개
```

두 Gradle JVM이 동시에 실행되면 이 묶음이 복제된다. 이는 포트 충돌이나 Git worktree 파일 충돌이 아니라 같은 Docker daemon의 CPU, 메모리, I/O, container startup 경합이다.

## Root Cause

격리 범위가 서로 다르다.

```text
Git worktree       source와 build directory 분리
Gradle workers     한 Gradle invocation 내부 직렬화
Testcontainers     현재 JVM/session의 container lifecycle 관리
Docker daemon      모든 worktree와 대화창이 공유
```

따라서 worktree 분리와 `maxParallelForks=1`만으로는 machine-wide Docker 실행을 직렬화할 수 없다. 한 JVM에서 여러 PostgreSQL이 보이는 것도 곧바로 leak을 뜻하지 않는다. cached Spring context가 살아 있는 동안 의도적으로 유지되는 컨테이너가 포함된다.

## Detection

1. 다른 Gradle/Testcontainers 실행이 있는지 공통 lock owner를 확인한다.
2. Gradle JVM과 Ryuk session 수를 확인한다.
3. 컨테이너가 실행 중인 JVM의 context cache 소유인지, 종료된 session의 잔여 자원인지 구분한다.
4. 동시에 두 JVM이 확인되면 production 실패가 아니라 환경 경합으로 먼저 분류한다.

## Prevention

- Agent가 실행하는 모든 Backend Gradle command는 `.agents/bin/gradle-safe`를 사용한다.
- wrapper는 `/private/tmp`의 공통 lock으로 모든 repository worktree와 대화창을 통틀어 한 번에 하나만 실행한다.
- lock 대기 중에는 두 번째 Gradle JVM을 시작하지 않는다.
- owner process가 종료된 stale lock만 자동 정리한다.
- 실행 중인 owner가 있으면 PostgreSQL이나 Ryuk container를 임의로 삭제하지 않는다.
- 집중 테스트를 먼저 실행하고 full suite는 test/inspect 단계에서 필요한 횟수만 실행한다.

Spring context별 PostgreSQL 자체를 하나로 합치는 리팩터링은 테스트 격리와 DB 초기화 계약을 함께 바꾸므로 별도 설계 대상이다. 현재 즉시 필요한 방어는 cross-process 실행 직렬화다.

## Escalation

- Status: automated-check
- Trigger: 두 개 이상의 Backend Gradle/Testcontainers JVM이 같은 Docker daemon에서 동시 실행
- Owner surface: Backend Gradle wrapper와 implement/test/review/inspect workflow
- Validation: 두 wrapper 실행 중 두 번째가 lock에서 기다리고 첫 번째 종료 후 시작하는지 확인

## Related

- Study: `docs/study/backend/testcontainers.md`
- [Spring Boot Testcontainers lifecycle](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Testcontainers JUnit 5 integration](https://java.testcontainers.org/test_framework_integration/junit_5/)

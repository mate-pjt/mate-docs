# Testcontainers의 cross-process 자원 경합

## 문제 상황

서로 다른 terminal, 대화창 또는 worktree에서 DB 통합 테스트와 code generation을 동시에 실행한다. 각 Gradle invocation 내부의 test parallelism은 낮은데도 여러 PostgreSQL container가 생성 중에 멈추거나 readiness timeout이 발생한다.

## 영향

- 테스트가 오래 정지하거나 `ContainerLaunchException`으로 실패한다.
- 정상 production code가 회귀로 오판된다.
- 실행 중인 container나 Ryuk을 고아 자원으로 보고 삭제하면 다른 build까지 연쇄 실패한다.
- CPU, 메모리와 disk I/O 경합 때문에 재현 결과가 흔들린다.

## 근본 원인

각 격리 장치의 범위가 다르다.

```text
Git worktree        source와 build directory 격리
Gradle worker 설정  invocation 하나의 병렬도 제어
Testcontainers      JVM 또는 session의 lifecycle 관리
Docker daemon       모든 process와 worktree가 공유
```

`maxParallelForks=1` 같은 설정은 한 Gradle invocation 내부만 직렬화한다. 다른 process가 시작한 Gradle JVM, Testcontainers session과 Docker workload까지 막지 않는다.

한 JVM에서 여러 container가 보이는 것도 곧바로 leak은 아니다. 서로 다른 Spring application context, migration test와 code generation이 각자의 container를 합법적으로 소유할 수 있다. 문제는 process 경계를 넘어 이 묶음들이 동시에 복제될 때 생기는 machine-wide 경합이다.

## 찾는 법

1. 공통 build lock의 owner와 대기 process를 확인한다.
2. 실행 중인 Gradle JVM, Testcontainers session, Ryuk과 DB container의 시작 시각을 함께 본다.
3. Container가 살아 있는 application context 소유인지, 이미 종료된 session의 잔여 자원인지 구분한다.
4. 두 개 이상의 build JVM이 같은 Docker daemon을 사용하는 동안에만 실패하는지 직렬 실행과 비교한다.
5. Readiness timeout 전에 CPU, memory, disk와 Docker event를 확인해 production assertion 실패와 환경 실패를 분리한다.

## 재발 방지

- 이 workspace의 Backend Gradle 명령은 repository root의 `.agents/bin/gradle-safe`로만 실행해 공통 lock을 공유한다.
- Lock 대기 중에는 우회해서 두 번째 Gradle JVM이나 Testcontainers session을 시작하지 않는다.
- Lock owner가 살아 있으면 lock, PostgreSQL container, Ryuk과 Gradle worker를 임의로 종료하지 않는다.
- Owner가 종료된 것이 확인된 stale 자원만 정리한다.
- Focused test를 먼저 실행하고 full suite는 workflow가 요구하는 횟수만 실행한다.
- Container 수 자체를 leak 판정 기준으로 삼지 않는다. JVM, Spring context와 session lifecycle까지 추적한다.
- 근본적으로 container 공유 방식을 바꾸려면 테스트 격리와 DB 초기화 계약을 별도 설계하고 검증한다.

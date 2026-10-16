# 중단이 필요한 Backend 배포

> 구 Backend가 쓰는 데이터와 새 Backend의 처리 계약이 함께 동작할 수 없을 때, 수집 유입을 멈추고 서버를 교체한 뒤 원래 수집 상태로 돌아오는 순서와 실패 경계를 설명한다.

이 문서는 아래 배포 정책과 서버 도구가 설치되고, 기존 운영 구성이 명시적으로 확인된 환경의 계약이다. 코드나 CI 검증 성공만으로 서버 도구 설치, 최초 구성 확인 또는 실제 운영 적용이 끝났다고 판단하지 않는다. 실제 설치·배포 상태와 적용 승인은 운영 기록과 Linear에서 확인한다.

## 일반 배포와 중단 필요 배포를 고르는 기준

일반 배포는 새 Backend를 먼저 띄우므로 잠시 구버전과 신버전이 같은 DB를 사용한다. 이 기간에 구버전의 쓰기나 남아 있는 처리 작업이 새 데이터 계약을 깨뜨릴 수 있다면, 구버전을 종료하기 전에 신버전을 시작해서는 안 된다. DB 변경이 있다는 이유만으로 모든 배포를 무중단으로 처리할 수는 없다.

Backend는 이 선택을 실행 JAR에 포함한 배포 정책으로 전달한다. `mode`는 배포 방식이며, `writer_epoch`는 DB에 쓰는 처리 계약의 세대다. Infra는 검증한 이미지의 정책과 운영 release 기록의 세대를 비교한다. 변경 SQL을 읽어 호환성을 자동 판정하는 장치는 아니다.

| 방식 | 선택 조건과 동작 |
| --- | --- |
| `rolling` | 구·신 Backend가 함께 동작할 수 있는 변경에 사용한다. 새 앱의 readiness를 확인한 뒤 HTTP 경로를 전환하고 구 앱의 연결과 종료를 기다린다. 운영 기록보다 writer epoch가 높아지는 이미지는 이 방식으로 허용하지 않는다. |
| `maintenance` | 구 writer와 남은 작업을 먼저 없애야 하는 변경에 사용한다. 수집과 HTTP 유입을 막고 구 앱 종료를 확인한 뒤 새 앱을 시작한다. 같은 epoch에서도 이 정책을 사용할 수 있다. |

필수 이미지 label이 없거나 정책·이미지 식별 정보가 맞지 않으면 배포를 거절한다. 정책 누락을 `rolling`으로 간주하지 않으며, 더 낮은 writer epoch나 오래된 배포 실행의 이미지도 거절한다. 이 정책 분기는 운영 배포에 적용된다. test 환경의 기존 rolling 경로는 운영 release 기록·probe·수집 차단을 사용하지 않는다.

## 산출물과 실행의 책임

Backend CI는 빌드와 검증을 마친 실행 JAR, Dockerfile과 배포 정책을 하나의 산출물로 묶는다. 게시 단계는 그 산출물 ID를 받아 source SHA, 파일 해시와 JAR 내부 정책을 다시 확인하고 이미지를 만든다. 게시를 위해 JAR를 다시 빌드하지 않는다.

운영 runner는 고정된 이미지 digest만 root 소유 배포 명령에 전달한다. 설치된 Infra 도구가 이미지 정책, 실제 컨테이너, HTTP 경로와 영속 상태를 대조하고 전환을 수행한다. Backend는 읽기 전용 전환 확인 프로그램인 probe를 제공하고, Infra는 그 결과를 해석한다. Infra가 업무 DB 집계 SQL이나 자격 증명 조회를 별도로 구현하지 않는다.

수집 실행과 업무 완료의 의미는 [나라장터 수집 Runtime 개요](../collection/overview.md)를 따른다. 배포 도구가 기다리는 Airflow의 실행 종료와 Backend 작업의 소진은 서로 다른 확인이다.

## 정상 전환 순서

아래 순서는 최초 설치가 끝난 환경에서 `maintenance` 정책의 새 이미지를 배포할 때 적용한다. Backend 배포 lock을 먼저 잡고 Pipelines 배포 lock을 잡아 서로의 전환을 겹치지 않게 한다.

1. **검증 산출물과 이미지를 준비한다.** Backend 빌드·검증·이미지 게시를 끝내고, 서버에서 digest와 정책, 설치 파일, release 기록, 구 Backend의 실제 식별 정보를 대조한다. 이미지 pull과 후보 Compose 검증은 서비스 중단 전에 끝낸다.
2. **기존 상태를 기록하고 읽기 전용 사전 확인을 한다.** HTTP 경로, 구 Backend, Airflow 컨테이너, scheduler 실행, DAG pause와 수집 차단 상태를 확인한다. 배포 단계와 Pipelines의 배포 중 상태를 영속화한 뒤 후보 이미지의 probe를 실행한다. 사전 probe의 `busy`는 남은 작업을 뜻하며, 조회 실패나 알 수 없는 결과와 구분한다.
3. **수집이 자연스럽게 끝나기를 기다린 뒤 새 유입을 막는다.** Airflow의 미종료 DagRun·TaskInstance가 없어질 때까지 기다린다. 실패로 끝난 실행도 종료된 실행에 포함되므로 여기서 idle은 수집 성공을 뜻하지 않는다. 유입 차단 장치인 admission gate를 닫는 트랜잭션 안에서도 idle과 기존 gate 식별 정보를 다시 확인한다. 기다리는 동안 계속 busy이거나 닫는 순간 새 실행이 들어오면 아래 보류 조건을 적용한다.
4. **예약 실행을 담당하는 scheduler를 정상 종료한다.** 같은 컨테이너와 실행인지 확인하고 자동 재시작을 끈 뒤 TERM을 보낸다. 정상 종료 기록, exit 0, PID 0과 OOM 부재를 확인해야 HTTP 전환으로 넘어간다. 이미 죽었거나 재시작한 scheduler를 배포 도구가 정상 종료한 것으로 인정하지 않는다. 이 동안 API·DAG processor·metadata와 닫힌 idle gate도 계속 확인한다.
5. **새 HTTP 요청을 차단하고 기존 연결·작업을 소진한다.** 아직 비어 있는 후보 슬롯으로 HTTP 경로를 바꿔 새 요청에는 503을 반환하고 구 Backend의 기존 연결이 끝나기를 기다린다. 이어서 probe가 집계하는 비호환 작업이 없어질 때까지 기다린다. 연결 수가 0이라는 이유만으로 비동기 작업까지 끝났다고 판단하지 않는다.
6. **구 Backend를 종료하고 잔여 상태를 다시 확인한다.** 구 컨테이너의 자동 재시작을 끄고 TERM을 보낸다. 정상 종료 코드 0 또는 143, PID 0, OOM 부재와 관리 대상 writer 프로세스 부재를 확인한다. 종료 뒤 probe도 `safe`여야 하며, 수집 gate·scheduler 정지·HTTP 경로가 그대로인지 다시 확인한다.
7. **신 Backend를 시작하고 readiness를 확인한다.** 시작 전에 migration이 진행됐을 수 있다는 phase와 새 writer epoch 하한을 기록한다. 준비한 동일 이미지로 후보를 시작하고 연속된 readiness 응답, HAProxy의 backend 정상 상태, 컨테이너 식별 정보와 writer 구성을 확인한다.
8. **원래 수집 상태를 복구하고 완료를 기록한다.** 이번 배포가 설치한 gate만 소유권을 확인한 뒤 연다. 같은 scheduler 컨테이너를 다시 시작하고, 새 실행 시각 이후의 heartbeat가 생성되고 다시 진전하는지 확인한다. 전체 readiness를 확인한 뒤 원래 재시작 정책을 복원하고 최종 Backend·Pipelines 상태와 release 기록을 확정한다.

배포 도구는 DAG의 pause 값을 쓰지 않는다. 처음부터 paused였던 DAG를 켜지 않으며, 처음부터 닫혀 있던 gate도 열지 않는다. 원래 gate가 닫혀 있었다면 모든 DAG가 paused여야 전환을 시작하고 scheduler를 복원할 수 있다. 복구 완료는 모든 DAG를 실행 가능한 상태로 만드는 것이 아니라 원래 상태를 보존하는 것이다.

## 읽기 전용 probe가 확인하는 범위

probe는 후보 이미지의 실행파일을 별도 프로세스로 실행한다. 고정된 요청과 EOF를 받아 제한 시간 안에 종료하며, DB는 읽기 전용 snapshot으로 조회한다. 입력·출력 형식, 요청한 세대 쌍과 응답, 프로세스 종료 결과를 함께 검산한다. 응답이 없거나 조회·스키마·이력이 불명확하면 `safe`로 추정하지 않는다.

이 계약이 지원하는 세대 쌍은 `0 → 1`과 `1 → 1`이며 각각 V128과 V129 스키마를 확인한다. 같은 epoch의 배포도 과거 계약의 작업을 조회한다.

`safe`와 `incompatible_nonterminal=0`은 전역 업종 Job 가운데 `legacy-unversioned` 또는 `industry-master-v2` 계약으로 남은 `RECEIVED`, `PROCESSING`, `RETRY_WAIT`가 없다는 뜻이다. 특정 수집 회차, 현재 선택 여부, 삭제 여부, 재시도 예정 시각을 이유로 집계에서 제외하지 않는다. 반대로 이 값은 v3 작업이나 다른 업무의 완료, 구 Backend 프로세스 부재를 증명하지 않는다. 그래서 수집 idle, HTTP drain, 구 프로세스 종료 확인을 별도로 수행한다.

## 보류와 중단 이후 실패를 구분한다

수집의 자연 종료를 기다리는 시간은 최대 600초다. 이 시간이 지나도 busy이면 구 서버를 유지할 수 있지만, 기존 gate·HTTP 경로·writer 구성과 Pipelines 상태를 확인할 수 있어야 정상 보류로 끝난다. gate를 닫는 순간 새 실행이 들어온 경우도 차단 트랜잭션이 되돌려졌고 기존 상태가 유지됐음을 확인해야 한다.

| 관찰한 상태 | 결과와 복구 경계 |
| --- | --- |
| 계속 busy이며 기존 상태 유지가 확인됨 | `DEFERRED_BUSY`와 exit 2로 보류한다. 기존 서버와 경로, gate와 DAG pause를 유지한다. 배포 성공이 아니다. |
| 상태 조회 실패, 차단 명령 timeout 또는 결과 불명 | 정상 busy 보류로 처리하지 않는다. 후속 전환을 멈추고 영속 기록과 실제 상태를 확인한다. 명령 응답을 잃었어도 효과가 이미 발생했을 수 있다. |
| scheduler 정지 또는 HTTP·작업 drain, 구 Backend 종료 확인 실패 | 후보를 시작하지 않는다. 해당 단계까지 바뀐 route·gate·재시작 정책과 실제 프로세스를 확인한다. 구 서버가 남아 있더라도 기존 HTTP 서비스가 유지된다고 단정하지 않는다. |
| 후보 시작 시도 이후 readiness 실패 | migration이 진행됐을 수 있으므로 구버전으로 자동 복귀하지 않는다. 새·구 컨테이너와 DB 변경 여부를 확인한 뒤 별도 복구 판단이 필요하다. |
| 수집 복원 시작 이후 scheduler 기동·heartbeat·최종 기록 실패 | 새 Backend와 실제 gate 상태를 확인한다. 이미 새 작업이 들어올 수 있으므로 gate를 다시 닫거나 새 작업을 중단하는 자동 복구를 하지 않는다. 완료로 기록하지 않는다. |

timeout, 취소와 기록 실패를 강제 종료, lock 삭제 또는 맹목적인 배포 재실행으로 넘기지 않는다. `maintenance`는 일반 rolling의 구 경로 복귀 절차를 호출하지 않으며, 미완료 배포 기록이 있으면 자동 재개·재시도를 거절한다.

복구 판단에는 다음 기록을 실제 route·컨테이너·scheduler·gate와 함께 대조한다. 기록의 마지막 phase가 실행 의도만 남긴 상태라면 실제 효과가 발생했는지를 별도로 확인한다.

| 기록 | 확인할 내용 |
| --- | --- |
| `/opt/mate/state/prod-maintenance.json` | operation과 phase, 전환 전 상태, 구·후보 컨테이너, gate 소유권, scheduler 종료·새 실행·heartbeat 근거 |
| `/opt/mate/state/prod-release.json`, `/opt/mate/state/prod.json` | writer epoch 하한, migration 가능성, 배포 이미지와 활성 슬롯의 일치 여부 |
| `/var/lib/mate-pipelines/deployment.json` | Backend 전환이 남긴 배포 중 표시와 원래 수집 상태 복원 여부 |

## 최초 설치와 이후 자동 배포의 책임

최초 설치는 관리자가 도구와 운영 구성을 확인하는 별도 작업이다. root 소유 배포 도구와 의존 파일, runner·권한·identity, 기존 이미지와 컨테이너, writer epoch와 `compose-slots-only` 구성을 확인해야 한다. release 기록이 없다는 이유로 기존 writer를 epoch 0으로 자동 채택하지 않는다.

도구 설치도 Backend → Pipelines 순서의 lock과 영속 설치 기록을 사용한다. 설치 도중 실패하면 `/opt/mate/state/ops-installation.json`을 근거로 후속 배포를 차단한다. 설치 성공, runner 준비, 이미지 검증과 실제 운영 전환은 각각 확인한다. 운영 배포 활성화도 최초 승인 이후의 별도 설정이다.

이후 자동 배포는 확인된 구성이 유지되는지 검사한다. 허용된 슬롯, 운영 identity mount, host UID와 JVM 프로세스 검사는 구성 이탈을 찾는 범위이며, 임의의 root 프로그램까지 모든 writer를 발견한다는 보장은 아니다. 최초 구성 확인을 코드 검사나 격리된 실물 검사로 대신할 수 없다.

## CI와 실제 Backend 실행파일 연동 검사의 범위

| 검사 | 확인하는 범위 | 성공으로 해석하면 안 되는 범위 |
| --- | --- | --- |
| Backend CI | Backend 빌드·테스트, 실행 JAR의 정책, Spring 시작 전 probe 분기와 입력·EOF·시간 제한, 검증 산출물 전달 계약 | 서버 도구 설치, 운영 identity·DB를 사용한 전환과 실제 수집 복원 |
| 기본 Infra CI | Infra 정적 검사와 일반 Docker 검사, 배포 순서·실패 경계·명시 입력 계약. `MATE_DOCKER_TESTS=1`, `MATE_BACKEND_RUNTIME_TESTS=0`을 사용한다. | 별도 Backend 산출물을 사용하는 실물 검사 두 건은 제외하므로 그 두 건의 성공을 뜻하지 않는다. |
| 명시적으로 요청한 Backend 실물 검사 | 준비된 실행 JAR를 패키징해 probe의 stdin·EOF·시간 제한과 실제 JVM/init의 정상 TERM 종료·잔여 프로세스 부재를 확인한다. | 운영 SSM·DB의 `safe/busy` 집계, 실제 서버 용량 또는 전체 운영 배포 |

실물 검사는 `MATE_BACKEND_RUNTIME_TESTS=1`과 `MATE_DOCKER_TESTS=1`뿐 아니라 다음 입력을 명시해야 한다.

| 입력 | 검산 기준 |
| --- | --- |
| `MATE_BACKEND_CHECKOUT` | 준비된 Backend checkout의 절대 경로. 실행 JAR·application Dockerfile·test 설정은 그 checkout 안의 고정 경로 파일이어야 한다. |
| `MATE_BACKEND_SOURCE_SHA` | 사전에 인수한 전체 commit SHA와 checkout HEAD가 같아야 한다. |
| `MATE_BACKEND_JAR_SHA256` | 사전에 승인한 JAR 해시와 원본·임시 복사본이 같아야 하며, 종료 후 원본도 다시 확인한다. |
| `MATE_BACKEND_RUNTIME_BASE` | 사전에 로컬에 준비한 `linux/amd64` runtime base. JVM 검사의 PostgreSQL 이미지도 로컬에 준비돼 있어야 한다. |

검사 대상 JAR에서 방금 계산한 해시를 승인값으로 쓰면 산출물 검산을 대신할 수 없다. source SHA는 checkout의 기준 commit을 확인하며, dirty 작업본을 허용하므로 JAR의 모든 소스가 그 commit에 포함됐다는 증거는 아니다. 실제 입력과 dirty 여부, JAR·Dockerfile·설정 해시 및 이미지 식별 정보를 인수 기록에서 함께 확인한다.

`MATE_BACKEND_RUNTIME_TESTS`가 미설정이거나 정확히 `0`일 때만 두 검사를 skip한다. 정확히 `1`이면 필수 입력 누락, 잘못된 형식·revision·checksum, application stage나 로컬 base 불일치는 실패다. 빈 값이나 다른 opt-in 값도 실패이며, 인접 checkout이나 기존 로컬 태그로 대체하지 않는다. fixture는 Gradle 빌드, 이미지 pull이나 runtime-base 빌드를 수행하지 않는다. skip은 검증 성공이 아니다.

## 계약과 검증 근거

아래 링크는 이 문서의 계약을 대조한 고정 소스다. 실제 설치 버전과 운영 적용 여부는 별도로 확인한다.

- [Infra의 일반 배포와 운영 정책 분기](https://github.com/mate-pjt/mate-infra/blob/d8a74774886706a6ad4a5a1180387d6dcec29ad5/ops/deploy.py), [maintenance 순서·gate 소유권·영속 상태](https://github.com/mate-pjt/mate-infra/blob/d8a74774886706a6ad4a5a1180387d6dcec29ad5/ops/backend_maintenance.py)
- [설치 lock과 완료 기록](https://github.com/mate-pjt/mate-infra/blob/d8a74774886706a6ad4a5a1180387d6dcec29ad5/ops/install.py), [전환 실패·복원 경계 검사](https://github.com/mate-pjt/mate-infra/blob/d8a74774886706a6ad4a5a1180387d6dcec29ad5/tests/test_backend_maintenance.py)
- [Backend의 검증 산출물과 이미지 전달](https://github.com/mate-pjt/mate-backend/blob/b71380eb259b4d4f69d09a2aaf26560ef340f9d4/.github/workflows/ci.yml), [실행 JAR의 probe 경계 검사](https://github.com/mate-pjt/mate-backend/blob/b71380eb259b4d4f69d09a2aaf26560ef340f9d4/ops/verify-cutover-runtime.py)
- [probe의 세대·스키마 선택](https://github.com/mate-pjt/mate-backend/blob/b71380eb259b4d4f69d09a2aaf26560ef340f9d4/mate-api/src/main/java/kr/co/mate/mate_api/application/service/deployment/CutoverProbeService.kt), [읽기 전용 집계와 이력 검산](https://github.com/mate-pjt/mate-backend/blob/b71380eb259b4d4f69d09a2aaf26560ef340f9d4/mate-api/src/main/java/kr/co/mate/mate_api/adapter/out/persistence/deployment/CutoverProbePersistenceAdapter.kt)
- [기본 Infra CI 범위](https://github.com/mate-pjt/mate-infra/blob/d8a74774886706a6ad4a5a1180387d6dcec29ad5/.github/workflows/ci.yml), [Backend 실물 검사의 명시 입력과 실패 조건](https://github.com/mate-pjt/mate-infra/blob/d8a74774886706a6ad4a5a1180387d6dcec29ad5/tests/test_backend_cutover.py)

## 관련 문서

- [나라장터 수집 Runtime 개요](../collection/overview.md)
- [Source payload 복구와 readiness](../collection/recovery-and-readiness.md)
- [시스템 전체 구조](../../overview/system-overview.md)

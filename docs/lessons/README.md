# Lessons

Lessons는 한 번의 작업 이력이 아니라, 다른 기능과 저장소에서도 다시 사용할 수 있는 실패 방지 지식이다. 진행 상태, 특정 issue의 승인 결과와 일회성 실행 로그는 Linear와 PR이 소유한다.

## 기록 기준

- 같은 종류의 실패가 다른 작업에서도 반복될 가능성이 높다.
- 원인을 모르고 재시도하면 시간, 데이터, 권한 또는 운영 안정성에 큰 비용이 든다.
- 코드와 로그에서 찾을 수 있는 신호와 구체적인 예방 방법이 있다.

각 문서는 다음 순서를 사용한다.

1. 문제 상황
2. 영향
3. 근본 원인
4. 찾는 법
5. 재발 방지

특정 issue 번호, 현재 진행 상태, 사라질 구현 파일명은 근거로 삼지 않는다. 반복 검증으로 충분히 기계화할 수 있는 예방책은 workflow rule, eval 또는 automated check로 승격한다.

## 목록

- [Airflow zero-length dynamic mapping과 trigger rule](airflow-zero-length-mapping-trigger-rule.md)
- [Kotlin compiler daemon과 Gradle JVM의 메모리 경계](kotlin-compiler-daemon-heap-boundary.md)
- [Service orchestration과 mapper 경계](service-extension-mapper-boundary.md)
- [Testcontainers의 cross-process 자원 경합](testcontainers-cross-process-contention.md)
- [Use case 시간 원천과 경계](usecase-time-boundary.md)

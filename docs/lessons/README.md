# Lessons Index

이 폴더는 반복 비용이 큰 문제의 원인, 탐지, 예방, 승격 경로를 기록한다.

## 기록 기준

- 같은 혼동이나 실패가 반복될 가능성이 큼
- 운영 장애, 권한 문제, 데이터 손상으로 이어질 수 있음
- repo 간 책임과 계약 경계가 흐려질 수 있음
- test, review, inspect가 재현 가능한 체크로 사용할 수 있음

## 품질 기준

- 문제와 영향
- 핵심 증상과 재현 조건
- root cause와 선택지
- detection과 prevention
- lesson → workflow rule → eval → automated check 승격 조건
- 관련 Linear issue, PR, architecture 문서

## 현재 lessons

- [Airflow zero-length dynamic mapping과 trigger rule](airflow-zero-length-mapping-trigger-rule.md)
- [Long Transaction 알림 설계 메모](long-transaction-notification.md)
- [Use Case 시간 경계 원칙](usecase-time-boundary.md)
- [Service와 Mapper 확장 함수 경계](service-extension-mapper-boundary.md)
- [Kotlin compiler daemon과 Gradle JVM의 메모리 경계](kotlin-compiler-daemon-heap-boundary.md)
- [Testcontainers와 여러 Gradle JVM의 Docker 자원 경합](testcontainers-cross-process-contention.md)

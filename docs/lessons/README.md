# Lessons Index

이 폴더는 반복되면 비용이 큰 문제 해결 기록을 남기는 곳이다.

작업 로그를 남기지 않는다. 대신 다음번 같은 문제가 생겼을 때 바로 판단할 수 있는 원칙과 예시를 남긴다.

## 기록 기준

기록한다:

- 같은 질문이 여러 번 반복될 가능성이 큰 경우
- 운영 장애나 데이터 정합성 문제로 이어질 수 있는 경우
- repo 간 역할 경계가 헷갈릴 수 있는 경우
- test/review/inspect agent가 다시 놓치기 쉬운 경우

기록하지 않는다:

- 단순 테스트 실패
- 일회성 오타
- Git commit으로 충분한 구현 세부사항
- 특정 workflow 실행에만 필요한 진행 체크리스트

## 품질 기준

lessons 문서는 문제 해결 기록이면서 동시에 블로그 초안처럼 읽혀야 한다.

좋은 lessons 문서는 다음 흐름을 가진다.

- 문제 상황을 이해시키는 도입
- 실제 증상과 핵심 로그
- 왜 처음에 헷갈렸는지
- 원인을 찾아가는 과정
- 선택지와 최종 해결
- 다음에 같은 문제를 막기 위한 최종 원칙
- 재발 방지 체크리스트

## 현재 lessons

- [Airflow zero-length dynamic mapping과 trigger rule](airflow-zero-length-mapping-trigger-rule.md)
- [Long Transaction 알림 설계 메모](long-transaction-notification.md)
- [Use Case 시간 경계 원칙](usecase-time-boundary.md)
- [Service와 Mapper 확장 함수 경계](service-extension-mapper-boundary.md)

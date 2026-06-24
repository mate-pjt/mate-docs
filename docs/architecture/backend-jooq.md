# Backend jOOQ 정책

## 결정

backend는 JPA를 제거하고 jOOQ 중심으로 전환한다.

## 이유

Mate는 나라장터 수집 데이터, 검색/추천 조건, batch upsert, JSONB 원본 저장 등 SQL 제어가 중요한 영역이 많다.

JPA와 jOOQ를 장기간 섞으면 다음 문제가 생긴다.

- 영속성 컨텍스트와 SQL 실행 경로가 섞인다.
- 동일 테이블의 변경 책임이 불명확해진다.
- batch/upsert/JSONB 처리에서 JPA 우회 코드가 계속 생긴다.

따라서 초기에 jOOQ로 정리하는 편이 이후 대공사를 줄인다.

## 모델 구분

- Controller DTO: HTTP 요청/응답
- Command/Query: application use case 입력
- Domain model: 비즈니스 의미와 규칙을 담는 plain Kotlin 객체
- Result/ReadModel: 조회 결과 또는 use case 반환
- jOOQ Record: repository 내부 DB I/O 전용

jOOQ generated record를 controller나 domain 바깥으로 흘리지 않는다.

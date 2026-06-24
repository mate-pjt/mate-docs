# ADR-0002 JPA 대신 jOOQ 사용

## 상태

Accepted

## 배경

backend는 Kotlin 전환 과정에서 JPA entity, converter, lazy proxy, setter 제한 같은 문제가 있었다.

또한 수집/정규화 도메인은 batch upsert, JSONB, 복합키, 동적 검색 조건처럼 SQL 제어가 중요한 요구가 많다.

## 결정

JPA를 제거하고 jOOQ 중심으로 전환한다.

## 결과

- DB 접근은 jOOQ repository가 담당한다.
- domain model은 plain Kotlin으로 유지한다.
- controller DTO, command/query, result/read model을 구분한다.
- jOOQ generated record는 repository 경계 밖으로 노출하지 않는다.

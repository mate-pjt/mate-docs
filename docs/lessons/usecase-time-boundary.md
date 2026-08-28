# Use case 시간 원천과 경계

## 문제 상황

한 유스케이스에서 application service, persistence adapter와 DB가 각각 `now`를 만든다. 생성·갱신 시각, lease 만료와 외부 원천 시각이 모두 timestamp라는 이유로 같은 규칙을 적용하거나, 반대로 아무 계층에서나 현재 시각을 읽는다.

## 영향

- 하나의 상태 전이에 기록된 `created_at`, `updated_at`, event 시각이 미세하게 갈라진다.
- Application server와 DB clock 차이 때문에 lease와 만료 판정이 흔들릴 수 있다.
- 재시도할 때 원래 사건 시각과 재처리 시각이 섞인다.
- 테스트마다 다른 clock과 DB 시간을 제어해야 해 경계값 검증이 불안정해진다.

## 근본 원인

Timestamp의 기술 타입은 같아도 의미와 권위 있는 시간 원천이 다르다.

| 시간의 의미 | 권위 있는 원천 | 예시 |
|---|---|---|
| 유스케이스가 관찰한 사건 시각 | application의 `Clock` | 사용자가 취소한 시각, 처리 요청 시각 |
| DB 동시성 판정 시각 | 같은 transaction의 database clock | lease claim, fencing, 만료된 job 선점 |
| Persistence primitive 내부 기록 시각 | 그 primitive가 선택한 하나의 `Clock` 또는 DB clock | batch 저장의 동일한 `saved_at` |
| 외부 원천의 업무 시각 | 외부 payload와 명시된 timezone | 공고 게시·변경·마감 시각 |

문제는 `Clock`이 어느 계층에 있는가 자체가 아니라, 하나의 불변식에서 어떤 시각이 기준인지 결정하지 않은 것이다. DB 상태와 비교하면서 application server 시각을 쓰거나, 외부 원천 시각을 현재 처리 시각으로 덮으면 의미가 깨진다.

## 찾는 법

1. 같은 call path의 `now()`, `CURRENT_TIMESTAMP`, DB clock 조회와 timestamp parameter를 모두 찾는다.
2. 각 timestamp를 사건 시각, 처리 시각, 동시성 판정 시각, 외부 원천 시각으로 이름 붙인다.
3. 하나의 상태 전이 또는 batch 안에서 현재 시각을 여러 번 읽는지 확인한다.
4. Lease와 만료 조건의 비교 양쪽이 같은 clock 기준인지 확인한다.
5. 재시도 테스트에서 최초 사건 시각이 보존되고 새 시도 시각만 갱신되는지 확인한다.

## 재발 방지

- 유스케이스 전체가 공유해야 하는 사건 시각은 application에서 한 번 읽어 command로 전달한다.
- Row lock, lease와 fencing처럼 DB 현재 상태와 원자적으로 비교해야 하는 시각은 같은 transaction의 database clock을 사용한다.
- Persistence primitive가 자체 audit 시각을 소유한다면 작업 시작에 한 번만 읽고 모든 관련 row에 재사용한다.
- 외부 원천 시각은 timezone과 의미를 확정해 별도 field로 전달하며 수집·저장 시각으로 대체하지 않는다.
- Helper가 임의로 현재 시각을 만들지 않게 `occurredAt`, `savedAt`, `databaseNow`처럼 의미가 드러나는 parameter를 전달한다.
- Application clock은 fixed clock으로 경계값을 테스트하고, DB clock 기반 동시성은 실제 PostgreSQL transaction test로 검증한다.
- 어떤 계층이 시간을 만들었는지만 검사하지 말고, 선택한 시간 원천이 해당 불변식과 재시도 계약에 맞는지 review한다.

# Source Payload Normalization Workboard

> Archive: 이 파일은 Linear 도입 전 사용하던 과거 진행판이다.
> 현재 작업 상태, 담당, 다음 액션은 Linear에서 관리한다.
> 새 작업은 이 파일이나 `workboard/`에 추가하지 않는다.

## Track

`source-payload-normalization`

## 현재 위치

Backend 기능 구현 기준으로 **목록 payload 기반 1차 정규화 파이프라인 구현은 완료**됐다.

주의: 아래 흐름은 당시 구현 완료 기록이다. 2026-07-02 설계 결정으로 장기 운영 방향은 Spring 내부 event 기반 자동 정규화가 아니라, Airflow가 source payload 저장 후 backend process API를 명시적으로 호출하는 방식으로 바뀌었다. 후속 구현은 Linear `MAT-18`을 따른다.

```text
Airflow 원본 page payload
-> backend internal API 수신
-> bid_notice_source_payloads JSONB 저장
-> source payload received event 발행
-> 비동기 dispatcher 실행
-> 나라장터 item parser
-> 정상 item은 bid_notices upsert
-> 실패 item은 실패 기록 저장
-> payload 상태 전이
-> recovery scheduler가 미처리/재시도 대상 재투입
```

다음 큰 흐름은 구현 추가가 아니라 `/test` -> `/review` -> `/inspect` 품질 workflow다.

## 목적

나라장터 원본 payload를 page 단위로 저장한 뒤, backend에서 공고 단위 도메인 데이터로 정규화한다.

## Slice Status

| Slice | 내용 | Implement | Test | Review | Inspect |
|---|---|---|---|---|---|
| S8-1 | 공통 event envelope와 virtual-thread dispatcher 기반 | Done | Done | Done | Done |
| S8-2 | 처리 상태, 원자적 claim, 실패 기록 스키마 | Done | Done | Done | Done |
| S8-3 | 나라장터 payload parser와 item 오류 분류 | Done | Done | Done | Done |
| S8-R | bid/source payload 헥사고날 패키지 경계 정리 | Done | Done | Done | Done |
| S8-R2 | input/output port 하위 책임 분리 | Done | Done | Done | Done |
| S8-R3 | legacy test package 경로 제거 | Done | Done | Done | Done |
| S8-R4 | Money 공통 value object 승격 | Done | Done | Done | Done |
| S8-4 | parser 결과를 bid notice upsert command로 변환 | Done | Done | Done | Done |
| S8-5 | page 처리 transaction과 status transition | Done | Done | Done | Done |
| S8-6 | 원본 저장 후 event 기반 즉시 처리 | Done | Done | Done | Done |
| S8-7 | ShedLock recovery scheduler와 제한 재시도 | Done | Done | Done | Done |

## 합의된 정책

- source payload는 나라장터 API 응답 page 단위로 저장한다.
- source payload 저장은 `requestKey` 기준 멱등 처리한다.
- soft-delete된 `requestKey`가 재수신되어도 운영자 삭제를 자동 복구하지 않고 duplicate success로 처리한다.
- 과거 구현은 원본 저장 성공 후 정규화 이벤트를 발행했다.
- 장기 운영 방향은 Airflow가 backend process API를 명시적으로 호출하는 방식이다.
- duplicate 수신은 이미 처리 대상이 존재하는 것으로 보고 자동 정규화를 다시 시작하지 않는다.
- 정규화 처리는 payload page 단위로 claim한 뒤 짧은 transaction 안에서 처리한다.
- item 데이터 오류는 부분 성공으로 처리하고 실패 item을 DB에 남긴다.
- 시스템 오류는 payload 전체 실패 또는 재시도 대상으로 처리한다.
- 멈춘 `PROCESSING`, 대기 시간이 지난 `RETRY_WAIT`, 미처리 `RECEIVED` payload는 recovery scheduler가 다시 dispatcher에 넣는다.
- 다중 서버 scheduler 중복 실행은 ShedLock으로 막고, lock 시간 기준은 DB time을 사용한다.

## 남은 범위

이 track에서 backend 구현 자체는 완료 상태다. 다음 workflow에서 확인할 것:

- `/test`: 정규화 전체 흐름의 테스트 매트릭스 확정과 누락 테스트 보강
- `/review`: 헥사고날 패키지 경계, transaction 경계, 비동기 이벤트 처리, ShedLock 설정 검토
- `/inspect`: 최종 QC, 미해결 P0/P1 finding 여부, workflow 문서 정합성 확인

이 track 이후의 별도 기능 후보:

- 나라장터 공고 상세 API 추가 수집
- 첨부파일 다운로드/분석
- 사용자용 공고 목록/상세 조회 API
- 회사 조건 기반 추천 로직
- mate-pipelines와 실제 E2E 검증

## 사용법

구현, 테스트, 리뷰 agent가 현재 track의 진행 상태를 맞출 때 이 파일을 본다.

작업 로그를 길게 남기는 곳이 아니라 slice별 상태와 중요한 합의만 유지한다.

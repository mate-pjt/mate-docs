# Long Transaction 알림 설계 메모

## 배경

과거에 "오래 걸리는 처리나 transaction이 있을 때 사용자에게 어떻게 알릴 것인가" 같은 논의가 반복될 수 있었다.

이 주제는 단순 UI 문구 문제가 아니라 backend transaction 경계, 비동기 처리, 상태 저장, 재시도, 사용자 경험이 함께 걸린다.

## 원칙

긴 작업을 HTTP 요청 하나에 묶어 오래 기다리게 만들지 않는다.

사용자에게는 "작업 접수"를 빠르게 응답하고, 실제 처리는 비동기로 진행한다.

## 추천 흐름

```mermaid
sequenceDiagram
    participant U as User
    participant API as Backend API
    participant DB as DB
    participant W as Worker

    U->>API: 긴 작업 요청
    API->>DB: job row 생성 PENDING
    API-->>U: 202 Accepted + jobId
    W->>DB: PENDING job 조회
    W->>DB: RUNNING으로 전환
    W->>DB: 결과 저장 SUCCESS/FAILED
    U->>API: job status 조회
    API-->>U: 현재 상태 반환
```

## 상태 예시

- `PENDING`: 요청 접수
- `RUNNING`: 처리 중
- `SUCCEEDED`: 성공
- `FAILED`: 실패
- `CANCELLED`: 취소

## 알림 방식

1차는 상태 조회 API와 화면 polling으로 충분하다.

이후 필요하면 다음을 추가한다.

- Server-Sent Events
- WebSocket
- 이메일/인앱 알림
- Airflow 또는 worker 완료 이벤트 기반 알림

## Mate 적용 후보

- 첨부파일 다운로드/텍스트 추출
- AI 자격조건 파싱
- 대량 공고 재처리
- 회사 외부 데이터 검증

## 피해야 할 것

- DB transaction을 오래 열어둔 채 외부 API나 AI 호출을 기다리는 구조
- 실패했는데 사용자에게 아무 상태도 남기지 않는 구조
- 요청 재시도 시 같은 작업이 중복 생성되는 구조
- 긴 작업을 controller-service 단일 호출로 끝내려는 구조

# ADR-0008 무상태 AI 서비스 분리와 비공개 객체 접근

## 상태

Accepted

## 맥락과 문제

Mate의 Backend는 사용자 권한, 회사 문서의 상태, 재시도 가능한 OCR 작업, 데이터베이스와 비공개 파일 저장소를 소유한다. OCR은 이미지나 PDF에서 문자를 읽어 구조화된 필드로 바꾸는 기능이며, Python 생태계의 모델과 운영체제별 이진 라이브러리를 사용한다.

AI 모델 실행을 Spring Backend 프로세스에 넣으면 배포 자원과 장애 범위가 결합된다. 반대로 별도 AI 서비스에 DB와 객체 저장소 자격증명까지 주면 한 OCR 기능을 위해 사용자 권한, 장기 작업 상태와 민감 파일 접근 책임이 두 서비스에 중복된다.

비공개 원본을 별도 서비스가 읽으려면 제한된 접근 경로도 필요하다. **객체 저장소**는 파일을 bucket이라는 보관 단위와 object key라는 내부 경로로 보관하는 S3 호환 저장소다. **Presigned URL**은 저장소 자격증명을 공개하지 않고 특정 객체와 HTTP 동작을 제한된 시간 동안만 허용하는 서명된 주소다. URL을 가진 동안에는 권한처럼 작동하므로 영구 URL이나 일반 로그 값으로 다루면 안 된다.

이 ADR에서 **무상태 AI 서비스**는 모델과 worker의 일시적인 메모리 상태조차 없다는 뜻이 아니다. 장기 업무 상태, 재시도 이력, 제품 DB와 객체 저장소 자격증명을 AI 서비스가 소유하지 않는다는 뜻이다.

## 검토한 대안

### OCR 모델을 Spring Backend에 포함

서비스 간 HTTP 호출은 사라진다. 그러나 JVM 애플리케이션 배포가 Python 모델, native library, 큰 메모리와 모델 초기화 시간에 결합되고 OCR 장애가 사용자 API의 장애 범위를 넓힌다.

### 별도 AI 서비스가 DB와 객체 저장소를 직접 소유

AI 서비스가 작업을 자율적으로 가져가고 결과를 저장할 수 있다. 대신 Backend와 AI가 job 상태, retry, 권한과 데이터 스키마를 함께 알아야 하며, AI runtime에 장기 자격증명을 추가해야 한다.

### 별도 무상태 AI 실행 서비스와 Backend 소유 workflow

모델 자원과 기술 의존성을 분리하면서 업무 상태와 권한을 Backend 한곳에 둘 수 있다. 대신 내부 HTTP 계약, readiness, timeout과 일시적인 파일 접근권을 안전하게 운영해야 한다.

## 결정

AI 기능은 `mate-ai`의 별도 내부 FastAPI 서비스에서 실행한다. FastAPI는 Python의 HTTP API 프레임워크다. 하나의 애플리케이션 안에서 OCR, 향후 문서 분석 같은 **업무 capability**, 즉 사용자에게 의미 있는 AI 기능을 각각 이름이 드러나는 API와 코드 영역으로 분리한다. 호출자가 임의의 모델명을 골라 실행하는 범용 API는 제공하지 않는다.

### Backend가 장기 상태와 권한을 소유

Backend는 다음 책임을 유지한다.

- 사용자와 회사 문서 접근 권한
- 문서 설명 정보와 정확한 객체 version
- 내구성 있는 OCR Job, lease, 재시도와 최종 실패
- 객체 저장소 자격증명과 presigner. Presigner는 제한된 URL을 만드는 서명 도구다.
- AI 응답 검증, 결과 저장과 이후 국세청·나라장터 검증

**Lease**는 정해진 시간 동안 worker 하나에 작업권을 주고, 시간이 지나면 다른 worker가 복구할 수 있게 하는 임대 기록이다.

Mate AI는 다음 책임만 가진다.

- 허용된 URL에서 한 객체 다운로드
- 실제 파일 형식, 크기, checksum과 품질 검사. **Checksum**은 파일이 바뀌지 않았는지 비교하는 디지털 지문이다.
- OCR provider 실행과 문서 종류·필드 판독. **Provider**는 같은 OCR 계약을 실제 모델이나 도구로 수행하는 구현체다.
- 동기 HTTP 응답으로 구조화된 결과 또는 분류된 실패 반환
- 모델 worker의 시작, timeout, 교체와 readiness

Mate AI는 제품 DB, 결과를 나중에 되돌려 보내는 callback API와 S3 자격증명을 갖지 않는다. 결과를 스스로 장기 저장하거나 Backend의 Job 상태를 변경하지 않는다.

### 짧은 수명의 정확한 객체 URL만 전달

Backend worker가 OCR Job을 선점할 때마다 객체 저장소 자격증명으로 정확한 object version의 GET URL을 서명한다. 현재 OCR URL의 유효시간은 2분이다. Backend는 내부 인증 token과 함께 Job·문서·version 식별자, 시도 횟수, presigned URL, SHA-256 checksum과 선언된 content type을 Mate AI에 보낸다.

```mermaid
sequenceDiagram
    participant B as Backend
    participant S as 비공개 객체 저장소
    participant A as Mate AI

    B->>B: 내구성 있는 OCR Job 선점
    B->>S: 정확한 객체 version의 2분 GET URL 서명
    B->>A: 내부 인증 요청 + URL + checksum
    A->>S: 허용 host에서 객체 다운로드
    A->>A: 형식·무결성 검사와 OCR
    A-->>B: 구조화된 결과 또는 실패
    B->>B: 응답 검증, 저장 또는 재시도 예약
```

Mate AI downloader는 허용된 scheme과 host만 받고 redirect를 따라가지 않는다. 최대 10MB까지만 읽고 다운로드한 bytes의 SHA-256을 요청 checksum과 비교한다. Presigned URL, checksum, 원문, 전체 OCR text와 추출 개인정보는 로그·예외에 노출하지 않는다.

Presigned URL은 AI에 영구 저장소 권한을 주지 않지만, 만료 전까지는 bearer capability다. 즉 URL을 가진 주체가 제한된 동작을 할 수 있으므로 짧은 수명, host allowlist, 내부 서비스 인증과 비노출 정책을 함께 적용한다.

### Local과 배포 runtime의 provider 경계

OCR의 업무 요청·응답 계약과 공통 분석 규칙은 provider와 분리한다.

- Local 기본 provider는 호스트에 로그인된 OpenAI Codex CLI다. 개발자가 별도의 Paddle package와 모델을 설치하지 않고 실제 문서 판독 경계를 확인하기 위한 경로다. Codex CLI는 필요한 문서 종류와 제한된 필드 후보만 구조화해 반환하도록 제한한다.
- `test`와 `production` 환경의 기본 provider는 PaddleOCR이다. 설정 검증은 이 환경에서 Codex CLI 선택을 거부한다.
- 배포용 Docker image는 고정된 Paddle dependency와 한국어 OCR 모델을 포함한다. Codex CLI와 개발자의 ChatGPT 로그인 자격은 image에 넣지 않는다.
- 두 provider의 원시 출력 형식은 다르지만 같은 문서 종류, 필드 상태, confidence와 실패 의미를 반환하는 공통 계약을 만족해야 한다. **Confidence**는 판독 결과에 대한 모델의 신뢰도 수치다.

이 결정은 특정 cloud, container orchestrator, replica 수나 network topology를 선택하지 않는다.

## 결과와 트레이드오프

좋아지는 점:

- Python 모델 dependency와 메모리·시작 시간의 장애 범위를 Spring Backend에서 분리한다.
- DB와 객체 저장소 장기 자격증명을 Backend에만 두어 AI 서비스의 권한 범위를 줄인다.
- Backend의 내구성 있는 Job과 제품 상태를 모델 provider 교체와 독립적으로 유지한다.
- Local에서는 가벼운 Codex CLI 경로를, 배포 runtime에서는 재현 가능한 Paddle image를 사용할 수 있다.
- 향후 AI 기능도 같은 FastAPI 애플리케이션 안에서 capability별 계약으로 추가할 수 있다.

감수하는 점:

- 내부 HTTP 인증, timeout, readiness와 응답 버전 호환을 운영해야 한다.
- OCR 실행 시점에 AI 서비스가 presigned URL의 host에 접근할 수 있어야 한다.
- URL이 짧게 살아 있어도 유출되면 만료 전 제한된 객체 읽기가 가능하므로 로그와 오류 응답의 비노출 검증이 필수다.
- Paddle 모델의 메모리 사용량, 프로세스 시작 뒤 모델을 처음 적재하는 시간과 worker 교체 시간을 AI 실행 환경에서 별도로 관리해야 한다.
- 서로 다른 provider가 같은 업무 의미를 내도록 공통 요청·응답 검증과 품질 기준을 유지해야 한다.

## 검증과 근거

- Backend 구현은 DB의 OCR Job을 lease로 선점하고, 각 시도에 2분짜리 exact-version GET URL을 새로 발급한 뒤 동기 Mate AI 응답을 저장하거나 재시도한다.
- Backend의 객체 저장소 설정은 자격증명 선택과 presigner를 소유한다. Mate AI 요청에는 저장소 자격증명이나 bucket·key 대신 presigned URL, checksum과 처리 식별 정보만 포함한다.
- Mate AI 애플리케이션에는 DB client, callback 처리와 S3 SDK가 없고, 내부 token으로 보호된 capability endpoint와 health/readiness endpoint만 조립된다.
- AI 설정과 테스트는 local 기본값이 Codex CLI이고 `test`·`production`에서는 Paddle이 기본이며 Codex CLI를 거부하는지 검증한다.
- Downloader와 API 테스트는 host allowlist, redirect 거부, 크기 제한, checksum 불일치, 내부 인증과 URL·checksum 비노출을 검증한다.
- Worker 테스트는 모델 적재 실패와 timeout 동안 readiness가 내려가고 worker 교체 뒤 회복하는지를 검증한다. 무상태 경계가 모델 process lifecycle을 없애는 결정은 아니다.
- 저장소에서 확인되는 배포 근거는 Paddle dependency와 모델을 포함한 Docker image 및 명시적 로컬 image 검증 profile까지다. 실제 production 배치 방식과 network topology는 확인할 수 없으므로 이 ADR에서 단정하지 않는다.

## 관련 문서

- [Mate 시스템 개요](../overview/system-overview.md)
- [Mate 용어집](../overview/terminology.md)

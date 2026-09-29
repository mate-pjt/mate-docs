# Mate 시스템 개요

이 문서는 Mate를 처음 접한 사람이 제품의 목적과 시스템 경계를 빠르게 이해하기 위한 출발점이다. 세부 API 명세나 배포 설계가 아니라, 현재 저장소에서 확인되는 큰 구조와 책임을 설명한다.

## 1. 목적과 범위

Mate는 공공 입찰에 참여하는 기업의 대표와 입찰 실무자가 나라장터 전체 공고를 일일이 뒤지지 않고, 자기 회사의 업종·면허, 참가 가능 지역, 관심 금액대에 맞는 공고를 먼저 찾도록 돕는 서비스다. 여기서 추천은 법적 참가 가능 여부를 확정하는 판정이 아니라, 검토할 가치가 높은 후보를 좁히는 일이다. 최종 참여 판단은 공고 원문과 자격조건을 확인한 사용자가 내린다.

시스템의 주요 책임은 다음과 같다.

- 나라장터 공고·면허 제한·참가 지역·기초 금액·품목·개찰 결과 등의 수집과 정규화
- 공고 목록·상세·관련 공고·개찰 결과 조회와 사용자별 공고 필터
- Google 로그인, 회원가입, 회사 소속·권한 관리
- 사업자등록증명 업로드, OCR(이미지에서 문자를 읽는 기술) 판독, 공식 외부 데이터 확인을 거친 회사 등록과 프로필 보강
- 수집 상태, 실패 항목, 재처리, 검토와 감사 기록을 다루는 운영 콘솔

추천은 법적 자격의 자동 확정이 아니라 공고 탐색을 돕는 후보 선정이다. `mate-ai`의 회사 인증 책임은 사업자등록증명 OCR 판독이며, 최종 검증과 회사 확정은 Backend가 소유한다.

## 2. 사용자와 운영자

| 역할 | 원하는 결과 | Mate와 만나는 지점 |
|---|---|---|
| 입찰 참여 기업 대표·실무자 | 관련 공고 탐색, 회사 기준 필터 저장, 공고 상세와 결과 확인 | 별도 소유의 실제 사용자 프론트 `mate-frontend` |
| 회사 대표·관리자 | 회사 등록, 구성원 초대·승인, 직급과 권한 관리 | 사용자 프론트와 Backend 회원·회사 API |
| Mate 서비스 운영자 | 수집 누락·실패 확인, 재처리, 데이터 검토, 감사 이력 확인 | `mate-admin` 운영 콘솔과 Backend 관리자 API |
| Mate 개발자 | 여러 로컬 서비스를 실행하고 상태·로그 확인 | 로컬 개발 전용 `mate-control-macos` |

`mate-web-reference`는 `mate-frontend` 화면 구조로 실제 Backend API 통합을 검증하는 실행 가능한 참고 구현이다. 제품 프론트를 대체하거나 병합 대상으로 삼는 저장소가 아니다.

## 3. 핵심 품질 시나리오

| 품질 목표 | 상황 | 기대 결과 |
|---|---|---|
| 추적 가능성과 멱등성 | 수집 작업의 순서와 재시도를 관리하는 Airflow가 같은 페이지를 다시 보내거나 사용자가 같은 변경 요청을 재시도한다 | 요청 키와 멱등 키로 중복 효과를 막고, 나라장터 원문은 재처리 가능한 증거로 보존한다. 멱등성은 같은 요청을 여러 번 보내도 결과가 한 번 보낸 것과 같아지는 성질이며, 네트워크 재시도 때문에 필요하다. |
| 부분 실패 내성 | 한 원본 페이지의 일부 항목만 필수 키 누락이나 형식 오류를 가진다 | 정상 항목은 반영하고 실패 항목은 별도로 기록한다. 페이지 전체를 버리거나 실패를 정상 데이터 없음으로 바꾸지 않는다. |
| 복구 가능성과 운영 가시성 | 외부 API, 정규화 작업 또는 회사 검증 단계가 일시 실패한다 | 처리 장부에 시도와 상태를 남기고 제한된 재시도 또는 운영자 재처리가 가능해야 한다. 현재 값, 갱신 중, 확인 필요, 데이터 없음은 서로 다른 상태로 구분한다. |
| 조회 경로의 안정성 | 나라장터 같은 외부 시스템이 느리거나 일시 중단된다 | 사용자의 공고 조회는 외부 API를 실시간 호출하지 않고 PostgreSQL의 정규화된 데이터를 읽는다. 외부 장애는 신규 데이터의 신선도에 영향을 주되 기존 조회 전체를 막지 않아야 한다. |
| 인증·민감정보 보호 | Google 로그인이나 사업자등록증명 처리가 진행된다 | OAuth(외부 서비스에 로그인을 위임하는 표준 방식) 공급자 토큰을 브라우저 URL에 싣지 않고, 짧은 수명의 일회용 자격과 브라우저 JavaScript가 읽을 수 없는 HttpOnly 쿠키를 사용한다. 문서는 제한 시간의 사전 서명 URL로 전송하며 토큰, URL, 원문과 추출 개인정보를 로그에 남기지 않는다. 사전 서명 URL은 파일을 객체 단위로 보관하는 저장소에서 제한된 시간과 동작만 허용하는 임시 주소다. |

## 4. 제약

- 나라장터와 공공데이터 API의 필드, 호출 한도, 지연, 정상 0건 응답을 존중해야 한다. 모르는 값은 추정해 확정값으로 저장하지 않는다.
- 원본 데이터와 처리 상태는 PostgreSQL에 보존한다. 스키마 변경은 DB 변경 스크립트를 순서대로 적용하고 이력을 남기는 Flyway로 관리해 환경마다 같은 구조를 유지한다. SQL 제어가 중요한 조회·일괄 저장에는 jOOQ를 사용한다. jOOQ는 Kotlin 코드에서 타입이 확인되는 SQL을 작성하게 해 복잡한 검색과 원본 처리의 의도를 분명히 하는 도구다.
- 수집 일정·재시도·과거 범위를 다시 채우는 백필은 Airflow가, 원본 해석·정규화·DB 복구는 Backend가 소유한다. 한쪽이 상대방의 내부 처리 절차까지 제어하지 않는다.
- 현재 사용자 소셜 인증 공급자는 Google이다. 회사 검증 결과는 OCR 하나만 신뢰하지 않고 국세청과 나라장터의 공식 응답, 사용자 확인, 필요한 운영 검토를 함께 사용한다.
- `mate-frontend`는 별도 소유의 제품 프론트다. Backend 통합 예시는 `mate-web-reference`에 격리하고 제품 소유권 경계를 넘지 않는다.
- 아래 그림은 논리적인 실행 책임과 연결을 나타낸다. 배포 노드 수, 클라우드 서비스, 고가용성과 비밀값 보관·교체 방식은 환경별 배포 설정과 운영 계약에서 확인한다.

## 5. C4 Context

C4는 시스템을 사람과 외부 시스템의 관계부터 실행 단위와 내부 구성요소까지 단계적으로 확대해 보는 표현 방식이다. Context는 가장 바깥 단계로, Mate가 누구와 무엇에 의존하는지를 보여준다.

```mermaid
flowchart LR
    USER["입찰 참여 기업 사용자<br/>대표·입찰 실무자"]
    COMPANY_ADMIN["회사 관리자<br/>구성원·권한 관리"]
    OPERATOR["Mate 서비스 운영자"]
    MATE["Mate<br/>공고 탐색·회사 정보·수집 운영"]
    NARA["조달청·나라장터 공공 API<br/>공고·업종·회사·결과 데이터"]
    NTS["국세청 사업자 API<br/>사업 상태·진위 확인"]
    GOOGLE["Google OAuth<br/>사용자 신원 확인"]
    STORAGE["S3 호환 객체 저장소<br/>회사 증명 문서 보관"]
    MAIL["메일 전달 시스템<br/>인증번호·팀 초대·맞춤 공고"]

    USER -->|"공고 탐색·필터·회사 등록"| MATE
    COMPANY_ADMIN -->|"소속·직급·권한 관리"| MATE
    OPERATOR -->|"상태 확인·검토·재처리"| MATE
    MATE -->|"수집·조회·회사 정보 확인"| NARA
    MATE -->|"사업자 검증"| NTS
    MATE -->|"로그인 위임"| GOOGLE
    MATE -->|"암호화 보관·제한된 접근"| STORAGE
    MATE -->|"안내 메일 제출"| MAIL
```

이 위임 방식 덕분에 Mate는 계정과 세션을 관리하되 사용자의 Google 비밀번호 보관 책임은 갖지 않는다.

## 6. Solution Strategy

Mate의 큰 해결 전략은 다음과 같다. 아래에서 `mate-backend`는 저장소를, `mate-api`는 그 저장소 안에서 실제 Spring Boot API를 실행하는 모듈을 뜻한다. 둘은 별도 서비스가 아니다.

1. **원본을 증거로 남기고 도메인 값은 별도로 만든다.** Source Payload는 외부 API가 준 원본 JSON이다. 먼저 원본을 보존한 뒤, 정규화라는 과정을 통해 공고·업종·지역·금액처럼 검색하기 쉬운 테이블로 바꾼다. 원천 오류를 추적하고 규칙이 바뀌었을 때 재처리하기 위해 필요한 분리다.
2. **오케스트레이션과 업무 해석을 분리한다.** 오케스트레이션은 여러 작업의 실행 순서와 재시도를 조율하는 일이다. Airflow는 언제 무엇을 수집할지 맡고, Backend는 받은 데이터의 의미와 저장 규칙을 맡는다.
3. **처리 제어는 공통화하고 원본은 도메인별로 분리한다.** 공통 processing Job이 선점, 시도 횟수, 재시도, 성공·부분 성공·실패를 관리한다. 공고 목록, 면허, 지역, 금액 같은 원문은 각 도메인 테이블에 보존해 제약과 추적성을 유지한다.
4. **사용자 조회와 외부 수집을 시간적으로 분리한다.** 사용자 API는 이미 정규화된 읽기 데이터를 조회한다. 외부 API 지연이 사용자 요청 지연으로 바로 전파되지 않고, 복잡한 필터도 SQL로 제어할 수 있다.
5. **Backend를 명시적 경계의 모듈러 모놀리스로 둔다.** 모듈러 모놀리스는 하나의 애플리케이션으로 배포하되 인증, 공고, 회사, 수집 같은 책임을 코드 경계로 나누는 구조다. Controller, use case, domain, port, adapter를 분리해 업무 규칙이 HTTP·DB·외부 서비스 세부사항에 묻히지 않게 한다.
6. **자동 판독을 확정 판정으로 과장하지 않는다.** 회사 문서 OCR, 국세청·나라장터 확인, 사용자 확인과 운영 검토를 상태가 보이는 단계로 연결한다. 불완전하거나 서로 다른 결과는 덮어쓰지 않고 제안·검토 대상으로 남긴다.

## 7. C4 Container와 Building Block L1

Container는 독립적으로 실행되거나 저장되는 큰 단위다. 아래 그림은 저장소와 현재 실행 책임을 연결한다. 개발·검증 전용 도구는 제품 런타임과 분리해 표시한다.

```mermaid
flowchart TB
    USER["입찰 참여 기업 사용자"]
    OPERATOR["Mate 서비스 운영자"]
    DEVELOPER["Mate 개발자"]

    subgraph PRODUCT["논리 제품 런타임"]
        FRONTEND["mate-frontend<br/>Next.js 제품 사용자 UI<br/>별도 소유"]
        ADMIN["mate-admin<br/>SvelteKit 운영 콘솔"]
        BACKEND["mate-backend / mate-api<br/>Spring Boot·Kotlin API와 비동기 처리기"]
        PIPELINES["mate-pipelines<br/>Airflow 수집 DAG"]
        AI["mate-ai<br/>FastAPI 사업자등록증명 OCR"]
        DB[("PostgreSQL<br/>업무 데이터·원본·처리 장부")]
        OBJECTS[("S3 호환 객체 저장소<br/>회사 문서")]
    end

    subgraph SUPPORT["개발·통합 검증 전용"]
        REFERENCE["mate-web-reference<br/>실제 API 통합 참고 구현"]
        CONTROL["mate-control-macos<br/>로컬 서비스 실행·상태·로그"]
        DOCS["mate-docs<br/>공유 지식, 비실행 저장소"]
    end

    NARA["조달청·나라장터 API"]
    NTS["국세청 API"]
    GOOGLE["Google OAuth"]
    MAIL["메일 전달 시스템<br/>prod: SES API · dev: Mailpit SMTP"]

    USER --> FRONTEND
    OPERATOR --> ADMIN
    FRONTEND -.->|"제품 사용자 API 경계"| BACKEND
    ADMIN -->|"관리자 HTTP API"| BACKEND
    PIPELINES -->|"원본 ingest·readiness·완료"| BACKEND
    BACKEND -->|"수동 DAG 요청"| PIPELINES
    PIPELINES -->|"공고·보강·결과 수집"| NARA
    BACKEND -->|"회사·보강 조회"| NARA
    BACKEND --> NTS
    BACKEND --> GOOGLE
    BACKEND --> MAIL
    BACKEND --> DB
    BACKEND --> OBJECTS
    BACKEND -->|"내부 OCR 요청"| AI
    AI -->|"짧은 수명의 읽기 URL"| OBJECTS

    REFERENCE -.->|"API 계약과 화면 상태 검증"| BACKEND
    DEVELOPER --> CONTROL
    CONTROL -.->|"로컬 실행·종료·로그"| BACKEND
    CONTROL -.-> PIPELINES
    CONTROL -.-> AI
    CONTROL -.-> ADMIN
```

### 저장소·컨테이너 책임

| 단위 | 현재 책임 | 경계 |
|---|---|---|
| `mate-frontend` | 실제 사용자가 접하는 Next.js 제품 프론트 | 별도 소유의 제품 경계다. Backend API 통합을 검증하는 참고 구현은 `mate-web-reference`가 소유한다. |
| `mate-web-reference` | OAuth, 회사 온보딩, 공고 목록·상세 등 실제 Backend 계약의 실행 가능한 통합 예시 | 제품 프론트도 운영 배포 대상도 아니다. |
| `mate-admin` | 수집·처리·검토·재처리·감사 기능을 제공하는 운영 콘솔 | 서비스 운영자용이며 일반 사용자 UI와 분리한다. |
| `mate-backend` / `mate-api` | `mate-backend` 저장소의 Spring Boot 실행 모듈 `mate-api`가 사용자·관리자·내부 API, 인증, 업무 규칙, 원본 정규화, 비동기 worker와 복구를 담당한다. | 현재 하나의 실행 단위이며 PostgreSQL이 상태의 기준이다. |
| `mate-pipelines` | 나라장터 호출 일정, 페이지 수집, 재시도, 백필, Backend 처리 완료 여부 확인 | Airflow 실행 이력 DB는 업무 원문 보관소가 아니며 원문 보존은 Backend가 맡는다. |
| `mate-ai` | 사업자등록증명을 판독하는 무상태 내부 FastAPI 기능 서버 | DB와 S3 자격을 직접 갖지 않고 Backend가 준 제한 URL만 읽는다. |
| `mate-control-macos` | PostgreSQL, Mailpit, Backend, AI, Pipelines, Admin의 로컬 실행과 로그 제어 | 개발자 Mac 전용이며 제품 또는 운영 제어면이 아니다. |
| `mate-docs` | 도메인, 아키텍처, 결정과 장기 지식 | 실행 코드와 현재 작업 상태를 저장하지 않는다. |

### Backend Building Block L1

Building Block L1은 한 컨테이너 안의 가장 큰 책임 구획이다. `mate-api`는 다음 경계를 가진다.

- **입력 어댑터**: 사용자·관리자 HTTP API, Airflow 내부 원본 접수 API, 정기 실행기가 외부 요청을 애플리케이션 명령으로 바꾼다.
- **인증·인가**: Google OAuth, access/refresh 세션, 회사 membership·permission을 검증한다.
- **공고·수집 처리**: Source Payload 접수, 공통 processing Job 선점·복구, 공고·업종·지역·금액·결과 정규화를 수행한다.
- **회사 온보딩·프로필**: 문서 업로드 상태, OCR·사업자 검증, 회사 등록, 공식 데이터 보강과 사용자 제안을 관리한다.
- **조회 애플리케이션**: 사용자 공고 목록·상세·필터와 운영 조회에 필요한 read model을 만든다. read model은 화면이나 API에 맞춰 DB 값을 읽기 쉽게 조합한 조회 전용 모양이다.
- **출력 어댑터**: jOOQ/PostgreSQL, 나라장터·국세청·Google HTTP, 객체 저장소, 메일, Airflow와 AI 연결의 기술 세부사항을 맡는다.

## 8. 큰 처리 흐름

### 공고 데이터 수집과 조회

1. Airflow가 정해진 기간이나 수동 백필 범위로 나라장터 API를 호출한다.
2. Backend가 공통 processing Job(처리 장부)과 도메인별 Source Payload를 같은 DB 트랜잭션으로 저장한 뒤 접수 결과를 돌려준다. 트랜잭션은 여러 DB 변경을 전부 성공시키거나 전부 취소해 원본과 처리 장부가 어긋나지 않게 하는 단위다.
3. Backend 비동기 처리기가 DB에서 처리권을 선점해 원문을 공고·업종·지역·금액·품목·결과 데이터로 정규화하고, 성공·부분 성공·실패 건수를 기록한다.
4. Airflow는 처리 완료 여부를 확인하고 해당 수집 단계의 완료를 알린다. 이 완료 신호가 있어야 응답 행이 없었던 공고도 미수집과 `NO_ROWS`를 구분할 수 있다.
5. 사용자와 운영자 API는 정규화된 데이터와 현재 수집 상태를 읽는다.

### Google 로그인

브라우저가 Backend에서 OAuth 거래를 시작하면 Google 로그인 화면으로 이동한다. Google callback은 Backend가 직접 검증하며, 기존 계정이면 짧은 수명의 일회용 완료 쿠키를 표준 브라우저 세션으로 교환한다. 신규 계정이면 Google에서 확인된 이메일과 제한 시간의 가입 상태를 사용해 약관 동의와 프로필 확정을 진행한다. 공급자 토큰이나 Mate access token은 redirect URL 또는 영구 브라우저 저장소에 두지 않는다.

### 회사 확인과 등록

인증된 사용자는 사업자등록증명을 객체 저장소에 직접 업로드하고 Backend에 완료를 알린다. Backend는 `mate-ai`에 짧은 수명의 읽기 URL을 주어 문서 종류와 핵심 필드를 판독하게 하고, 국세청과 나라장터 공식 API로 사업 상태·진위·조달업체 정보를 확인하거나 보강한다. 결과와 출처를 사용자가 확인할 후보안으로 제시한 뒤 회사명·주소·업종 등 허용된 값을 확인해 회사를 등록한다. 사업자번호만으로 시작하는 경로도 별도로 존재하지만, 자동으로 얻지 못한 정보와 미확인 상태를 검증 완료처럼 표시하지 않는다.

### 안내 메일 전송과 운영 상태

인증번호·팀 초대·맞춤 공고는 기능별 안내 내용을 작성하고, 제목·본문·주소를 담은 하나의 메일 봉투인 MIME을 확정해 한 수신자에게 제출한다. 맞춤 공고는 실제로 제출할 MIME의 크기를 검사하며, 검사 후 내용을 다시 만들지 않는다. 기능별 업무 결과와 재시도 정책은 각 기능이 소유한다. 자세한 업무 규칙은 [알림 도메인 안내](../domain/notification/overview.md)에서 확인한다.

| 환경 | 전송과 설정 경계 |
|---|---|
| 운영 `prod` | SES v2 API의 Raw `SendEmail`을 사용한다. SSM의 SES 리전과 configuration set을 필수로 검증하고, SMTP 설정이나 자동 fallback에 의존하지 않는다. |
| 개발 `dev` | Mailpit SMTP를 사용한다. SES client와 자격 증명 공급자를 만들지 않는다. |
| 테스트 `test` | SMTP 또는 전송 대역으로 계약을 검증하며 실제 운영 SES에 의존하지 않는다. |

운영 자격 증명은 기본 자격 증명 체인(`DefaultCredentialsProvider`)으로 조회한다. 운영 profile의 `credential_process`와 Roles Anywhere가 임시 자격 증명을 공급하고 갱신하는 구성이 전제다. 기본 체인에서 환경의 장기 키가 먼저 선택되지 않는지, helper가 실제 운영 환경에서 실행되는지는 배포 환경에서 별도로 확인해야 한다.

SES SDK의 제출 시도는 한 번이다. 명확한 요청 제한 미접수만 맞춤 공고의 기존 제한 재시도(30초·120초 대기, 최초 포함 최대 3회)에 연결한다. timeout·응답 유실·5xx처럼 접수 여부를 모르면 `UNKNOWN`으로 남기고 자동 재발송하지 않는다. SES 접수 성공은 수신함 도착 보장이 아니며, production access·sandbox·발송 한도·권한과 실제 전달 상태는 별도 운영 점검 대상이다.

인증이 필요한 `/actuator/health/mail`은 개발 SMTP에만 제공한다. 운영에는 mail health group이나 SES 상태를 주기적으로 조회하는 health 검사가 없다. 메일 장애는 liveness의 생존 상태와 readiness의 준비 상태·DB 검사에 섞지 않는다. 운영 메일 상태는 민감정보를 제외한 발송 결과와 별도 SES 운영 점검으로 확인한다.

운영 장애 시 발송을 중지하고 SES를 지원하는 검증 이미지 또는 수정 이미지로 복구한다. SES 전용 SSM을 사용하는 상태에서 이전 SMTP 전용 운영 이미지를 단순 재배포하는 것은 유효한 복구가 아니다.

### 운영 복구

운영자는 `mate-admin`에서 collection run, 원본 처리 Job, 실패 항목과 검토 대상을 확인한다. 재처리는 새 시도와 감사 기록을 남기며, 과거 실패를 삭제하거나 원본을 덮어써서 성공처럼 만들지 않는다.

## 9. 횡단 관심사와 상세 문서

횡단 관심사는 여러 기능에 공통으로 영향을 주는 설계 주제다. 현재 존재하는 문서는 다음 경로에서 이어서 읽는다.

- 제품 도메인과 공고 탐색의 의미: [공고 찾기와 관련 공고](../domain/bid/matching-and-related-notices.md)
- Airflow와 Backend의 전체 수집 경계: [나라장터 수집 Runtime 개요](../runtime/collection/overview.md)
- 원본 보존과 비동기 처리: [Source payload 처리](../runtime/collection/source-payload-processing.md)
- DB 기반 작업 선점·재시도·복구: [Source payload 복구와 readiness](../runtime/collection/recovery-and-readiness.md)
- Backend SQL과 계층 경계: [jOOQ와 트랜잭션 경계](../architecture/persistence/jooq-and-transaction-boundaries.md)
- Google 로그인과 브라우저 보안 흐름: [Google 브라우저 로그인](../runtime/auth/google-browser-login.md)
- 회사 정보·인증·권한의 업무 규칙: [회사 도메인 안내](../domain/company/README.md)
- 회사 문서 업로드부터 등록 확정까지: [회사 등록 검증 Runtime](../runtime/verification/company-registration.md)
- 수집 오케스트레이션 결정: [ADR-0001 Airflow를 수집 경로로 사용](../decisions/ADR-0001-use-airflow-for-collection.md)
- 부분 성공 결정: [ADR-0003 Source Payload 부분 성공 처리](../decisions/ADR-0003-source-payload-partial-success.md)
- Backend 소유 비동기 처리 결정: [ADR-0006 Backend 비동기 Source Payload 처리 Job 사용](../decisions/ADR-0006-backend-owned-async-source-payload-processing.md)

논리 시스템 개요와 실제 배포 구성은 구분한다. 운영 배포 구조·비밀 관리·관측성은 대상 환경의 설정과 운영 근거로 확인한다.
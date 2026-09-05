# 회사 등록 검증 Runtime

이 문서는 사업자등록증명 한 건이 브라우저를 떠난 뒤 어떤 프로세스가 파일, 작업 상태와 최종 판정을 소유하는지 설명한다. 핵심은 OCR 실행을 별도 서비스로 분리하면서도 민감 파일의 장기 권한과 재시도 가능한 업무 상태를 Backend 한곳에 남기는 것이다.

## 왜 Backend와 Mate AI를 나누는가

OCR은 Python 모델, 큰 메모리와 운영체제별 라이브러리가 필요하다. 이를 Spring Backend 프로세스에 넣으면 모델 장애와 사용자 API 장애 범위가 결합된다. 반대로 Mate AI에 제품 DB와 객체 저장소 자격증명을 주면 한 번의 문자 추출을 위해 회사 권한, 장기 작업 상태와 민감 파일 접근 책임이 중복된다.

따라서 Backend는 workflow와 권한을 소유하고, Mate AI는 제한된 원본을 받아 한 번 판독한 뒤 동기 응답으로 돌려주는 무상태 실행 서비스로 둔다. 여기서 무상태는 모델 worker의 메모리까지 없다는 뜻이 아니라, 제품 DB·장기 Job·재시도 이력·객체 저장소 자격증명을 소유하지 않는다는 뜻이다.

## 책임 경계

| 책임 | 브라우저 | Backend | 비공개 객체 저장소 | Mate AI |
| --- | --- | --- | --- | --- |
| 사용자 인증과 문서 권한 | 로그인 자격을 보냄 | 소유·검사 | 알지 못함 | 알지 못함 |
| 원본 업로드 | 서명된 `PUT` URL과 header로 직접 전송 | upload session, metadata와 서명 발급 | 비공개 object와 version 보관 | 관여하지 않음 |
| 파일 무결성 | 업로드 전 SHA-256 계산 | 완료 때 크기·MIME·checksum·암호화·version 확인 | HEAD와 exact version 제공 | 다운로드 후 checksum 재확인 |
| OCR 실행 | 상태만 조회 | 내구성 있는 Job, lease, 시도와 결과 저장 | 2분 exact-version `GET` 제공 | 형식·품질·문서 종류·필드 판독 |
| 공식 검증 | 결과를 확인 | 발급일, 국세청 진위·상태, 나라장터 제안과 재시도 소유 | 관여하지 않음 | 수행하지 않음 |
| 최종 회사 등록 | 확인값과 선택 제출 | 최신 proposal·identity·권한을 transaction에서 확정 | 문서 근거 보관 | 수행하지 않음 |

## 전체 실행 순서

```mermaid
sequenceDiagram
    participant U as 브라우저
    participant B as Backend
    participant S as 비공개 객체 저장소
    participant A as Mate AI
    participant N as 국세청
    participant G as 나라장터

    U->>B: 문서 metadata와 SHA-256으로 upload session 생성
    B-->>U: 10분 PUT URL과 서명 header
    U->>S: 비공개 object 직접 업로드
    U->>B: 업로드 완료 요청
    B->>S: HEAD로 metadata와 immutable version 확인
    B->>B: OCR Job을 원자적으로 생성
    B->>S: exact version의 2분 GET URL 서명
    B->>A: 내부 인증 + Job identity + URL + checksum
    A->>S: redirect 없이 제한 크기로 다운로드
    A->>A: 실제 형식·checksum·문서 종류·필수 기본정보 판독
    A-->>B: 동기 구조화 결과 또는 분류된 실패
    B->>B: 응답 identity·계약·발급일 검증과 결과 저장
    B->>N: 진위 일치 확인
    B->>N: 계속사업 상태 확인
    B->>G: 회사 기본정보와 업종 제안 조회
    B-->>U: 확인 가능한 현재 proposal
    U->>B: 사용자 확인과 최종 등록
    B->>B: 최신 revision과 충돌을 다시 확인해 VERIFIED 확정
```

국세청 불일치나 휴·폐업이면 나라장터 조회로 진행하지 않는다. 나라장터 미등록은 성공적인 `자료 없음`으로 저장할 수 있으며, 외부 통신 실패와 구분한다.

## 업로드와 비공개 object 접근

브라우저는 PDF, JPG 또는 PNG의 크기와 SHA-256을 계산해 Backend에 보낸다. Backend가 발급하는 업로드 URL은 10분 동안 정해진 `PUT`, `Content-Type`, checksum header와 서버 측 암호화 조건에만 유효하다. 전체 upload session은 30분이며 URL만 만료된 경우 session 안에서 갱신할 수 있다.

업로드 완료 요청을 받으면 Backend는 객체 저장소의 HEAD 결과가 기대한 크기, MIME, checksum, 암호화와 immutable version을 모두 갖는지 확인한다. 일치한 경우에만 해당 version과 OCR Job을 함께 확정한다. 무결성 불일치는 `REUPLOAD_REQUIRED`로 남기고 정확한 실패 version 삭제를 시도한다.

OCR worker가 작업을 선점할 때 Backend는 저장소 자격증명으로 **그 object의 정확한 version**에 대한 2분짜리 `GET` URL을 새로 만든다. Mate AI에는 bucket·key나 저장소 자격증명을 주지 않고 내부 서비스 token, Job·문서·version·시도 식별자, URL, SHA-256과 선언 MIME만 보낸다.

Presigned URL은 공개 URL이 아니다. 만료 전에는 URL 자체가 읽기 권한처럼 작동하므로 URL, checksum, 원문과 추출 개인정보를 로그나 예외에 남기지 않는다.

## Mate AI가 하는 검사

Mate AI downloader는 설정된 scheme과 host allowlist만 허용하고 redirect를 따라가지 않는다. 최대 10MB까지만 읽으며 받은 bytes의 SHA-256을 Backend가 준 값과 비교한다. 그다음 실제 파일 형식과 페이지를 검사하고 OCR provider 결과를 공통 계약으로 변환한다.

성공 응답은 사업자등록증명 문서 종류, 문서 종류 confidence, 사업자번호·회사명·대표자명·개업일·사업장 주소·발급일과 각 confidence, 실제 content type, 페이지 수와 실행 식별자를 포함한다. 필수값 누락, 낮은 confidence, 사업자등록증·다른 문서, 손상 파일과 checksum 불일치는 분류된 실패다.

Mate AI는 이 결과를 DB에 저장하거나 나중에 callback하지 않는다. Backend가 동기 응답의 Job·문서·version·checksum, 허용 enum과 결과 모양을 다시 검사한 뒤에만 장기 상태에 반영한다. 발급일 30일 정책과 국세청·나라장터 호출도 Backend 책임이다.

## 사용자에게 보이는 처리 상태

내부 상태는 "HTTP 요청이 끝남"과 "회사 등록 가능"을 구분한다.

| 상태 묶음 | 의미 | 다음 동작 |
| --- | --- | --- |
| `UPLOAD_READY` | upload session은 있으나 완료된 object가 확정되지 않음 | 같은 metadata와 파일로 업로드를 이어 간다. |
| `OCR_PENDING`, `OCR_PROCESSING`, `OCR_RETRY_WAIT` | Backend Job이 대기·선점·일시 실패 재시도 중 | 화면은 현재 document ID를 polling한다. |
| `OCR_FAILED` | 재업로드로 분류되지 않은 OCR 실행 실패가 terminal 상태가 됨 | 보존 시간 안에 같은 object로 수동 재시도할 수 있다. |
| `REUPLOAD_REQUIRED` | 문서 종류·필드·발급일·무결성 등 입력 자체를 바꿔야 함 | 새 교체 후보 version을 업로드한다. |
| `OCR_SUCCEEDED`, `VERIFICATION_PENDING` | 필드 추출은 끝났고 공식 검증이 대기·진행 중 | OCR 값을 진위 인증으로 표시하지 않고 기다린다. |
| `VERIFICATION_FAILED` | 인증에 필수인 공식 검증 호출 같은 운영 실패가 자동 시도를 소진함 | 같은 OCR 결과로 공식 검증을 수동 재시도할 수 있다. |
| `VERIFICATION_REJECTED` | 국세청 진위 불일치 또는 계속사업 아님 | 인증 등록을 진행하지 않고 다른 문서나 경로를 선택한다. |
| `COMPANY_CONFIRMATION_REQUIRED` | 공식 검증을 통과한 현재 proposal이 사용자 확인을 기다림 | 정보 확인, 재업로드, 사업자번호 방식, 둘러보기 중 선택한다. |
| `VERIFIED` | 사용자 확인과 최종 transaction까지 완료 | 인증 회사와 문서 근거가 연결된다. |

## 실패와 재시도 경계

OCR과 공식 사업자 검증은 각각 내구성 있는 Job과 lease를 사용한다. 일시 실패는 첫 실행 뒤 5초, 10초, 15초 간격으로 재시도해 총 네 번 실행한다. worker가 응답 전에 사라지더라도 lease 만료와 DB 상태로 다른 worker가 복구할 수 있다.

모든 실패를 같은 방식으로 재시도하지 않는다.

- timeout, engine·외부 API 일시 장애와 내부 일시 실패는 제한된 자동 재시도 대상이다.
- 문서 종류 불일치, 필수값 누락, 낮은 confidence, 미래·만료 발급일, 손상·무결성 문제는 같은 입력을 반복해도 나아지지 않으므로 재업로드 대상으로 끝낸다.
- 국세청 진위 불일치와 휴·폐업은 통신 실패가 아니라 인증 거절이다.
- OCR 자동 재시도를 소진하면 실패 시점부터 24시간 동안 같은 exact object로 수동 재시도할 수 있다.
- 공식 검증 자동 재시도를 소진하면 24시간 동안 같은 OCR 결과로 국세청·나라장터 확인을 다시 시작할 수 있다. 원본을 다시 OCR하지 않는다.

최종 등록은 처음 읽었던 화면을 그대로 믿지 않는다. proposal revision, document version, 사업자 identity, 권한, 현재 소속과 충돌 선택을 같은 transaction에서 재검증한다.

## 새로고침·응답 유실·이탈 때 무엇을 보존하는가

| 상황 | 보존하는 것 | 보존하지 않는 것 |
| --- | --- | --- |
| 문서 생성 요청의 응답 유실 | 탭의 `sessionStorage`에 Account 귀속, idempotency key와 metadata digest를 가진 pending intent를 남기고 같은 요청을 replay한다. Backend 요청이 성공했다면 같은 키로 같은 문서 session에 수렴한다. | 원본 파일 bytes, 원본 metadata 값, presigned URL, access token과 추출값을 브라우저 상태에 저장하지 않는다. 같은 파일은 사용자가 다시 선택해야 한다. |
| 업로드 후 새로고침 | Backend의 document·version·Job 상태와 탭의 비민감 document 식별자를 사용해 polling을 이어 간다. | 브라우저 메모리의 `File` 객체와 만료된 URL은 복구하지 않는다. |
| OCR·공식 확인 일시 실패 | exact version 또는 OCR result, 시도 횟수, 다음 시도 시각과 실패 분류를 DB에 남긴다. 상태 조회 실패는 Job을 새로 만들지 않고 다시 조회한다. | Mate AI가 별도 작업 장부나 callback 상태를 보존하지 않는다. |
| 재업로드 선택 | 같은 문서 series에 새 후보 version과 새 upload session을 만들며 기존 current를 교체 기준으로 유지한다. | 실패 version의 값을 새 version의 OCR 결과인 것처럼 재사용하지 않는다. |
| 사업자번호 방식으로 이동 | 문서 인증과 분리된 공개 정보 연결을 시작한다. 기존 문서 상태를 미인증 등록의 인증 근거로 사용하지 않는다. | 이동만으로 `VERIFIED`나 `UNVERIFIED` 회사를 자동 생성하지 않는다. |
| 회사 등록 없이 둘러보기 | 서버에 이미 접수된 문서와 Job은 그 상태 계약에 따라 남고, 나중에 현재 상태를 다시 조회할 수 있다. | 회사, 소속 또는 인증 상태를 만들지 않는다. 이탈을 성공 완료로 기록하지 않는다. |

현재 Web 참고 구현은 응답을 받기 전의 pending 문서 요청이 있으면 다른 등록 화면보다 문서 복구를 먼저 안내한다. "나중에 재시도"로 공고를 보더라도 pending intent를 자동 폐기하지 않는다. 브라우저 상태는 인증 등록 완료, 이미 인증된 회사로 확정된 분기, 또는 resolved 문서를 더 이상 읽을 수 없다는 403·404 응답을 확인한 경우에만 정리한다.

## 관련 문서

- [회사 등록과 검증](../../domain/company/registration-and-verification.md)
- [회사 개요와 프로필](../../domain/company/overview-and-profile.md)
- [ADR-0008 무상태 AI 서비스 분리와 비공개 객체 접근](../../decisions/ADR-0008-separate-stateless-ai-service-and-private-object-access.md)
- [ADR-0010 인증 회사와 미인증 회사 등록을 분리](../../decisions/ADR-0010-verified-and-unverified-company-registration.md)

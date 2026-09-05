# 회사 합치기와 분쟁

> 회사 합치기는 같은 사업자번호에 인증 회사와 기존 미인증 회사가 충돌할 때, 기존 구성원과 수동 설정을 바로 지우지 않고 검토·판정·정리하는 사건 수명주기다.

## 사용자는 왜 이 흐름을 만나는가

한빛건설의 직원들이 사업자번호만으로 미인증 회사를 먼저 만들어 Mate를 쓰고 있다고 하자. 나중에 다른 사용자가 공식 사업자등록증명으로 같은 사업자를 인증할 수 있다.

이때 새 인증 회사를 곧바로 기준으로 삼고 기존 회사를 삭제하면 기존 구성원, 직급, 사용자가 확인한 업종·시공능력·인증 정보, 공고 관심 금액대, 대기 초대와 문서를 잃을 수 있다. 반대로 두 회사를 무기한 그대로 두면 사용자는 어느 회사가 기준인지 알기 어렵다.

Mate는 이 충돌을 단순한 중복 행 삭제로 다루지 않는다. 새 인증 회사와 보호할 기존 회사를 연결한 case를 만들고, 누가 검토를 요청했는지, 누구를 어떤 직급·권한으로 옮길지, 거절과 이의제기, 운영 판정과 정리 결과를 남긴다.

## 핵심 용어

| 용어 | 쉬운 설명 | Mate에서의 의미 |
| --- | --- | --- |
| 인증 회사(verified company) | 공식 문서 인증을 통과한 기준 회사 | 현재 사업자 identity의 `verified company`가 된다. |
| 원본 회사(source company) | 먼저 존재한 미인증 회사 | 검토와 이의제기 기회 동안 보호하고, 결과에 따라 이전·복구·정리한다. |
| 합치기 case | 충돌 전체를 기록하는 사건 | 두 회사, 구성원별 결정, 수동 설정, 기한, revision, 판정과 정리 상태를 잇는다. |
| cross-company case | 새 인증 회사와 기존 회사가 다른 경우 | 기존 회사가 7일 안에 검토를 요청할 수 있다. |
| in-place member review | 기존 회사 ID를 그대로 인증하되 기존 구성원을 검토하는 경우 | 외부 인증자가 기존 회사에 새 관리자로 들어온 때 생성된다. 두 회사 사이 데이터 이전은 없다. |
| 구성원 결정 | source 구성원 한 명의 처리 결과 | `PENDING`, `APPROVED`, `REJECTED` 중 하나이며, 승인 시 target 직급·권한을 함께 정한다. |
| 수동 설정 결정 | source가 직접 관리한 값을 옮길지 정하는 선택 | cross-company에서 `TRANSFER` 또는 `SKIP`을 고른다. |
| 이의제기(appeal) | 합치기 거절에 공식 판단을 요청하는 연락 | 거절 뒤 3일 안에 해당 leaf를 가진 source 구성원이 제출한다. |
| cleanup | source 사용을 끝내고 문서와 회사 소유 데이터를 정리하는 작업 | 시작 transaction과 재시도 가능한 비동기 작업을 나눈다. |
| revision | 오래 열린 화면의 결정을 막는 사건 버전 | 구성원 결정, 설정 결정, 대표자 승인, 상태 전이마다 증가한다. |

## 인증 충돌에서 선택할 수 있는 길

미인증 회사가 이미 있을 때 현재 선택지는 `기존 회사 이어서 사용`과 `새 인증 회사 만들기`다. 다만 모든 사용자에게 항상 둘 다 열리는 것은 아니다.

| 요청자의 현재 상태 | 허용되는 선택 | 결과 |
| --- | --- | --- |
| 활성 회사 소속이 없음 | 기존 회사 이어쓰기 또는 새 인증 회사 만들기 | 이어쓰기를 고르면 외부 인증자 경로, 새 회사를 고르면 cross-company case가 된다. |
| 기존 미인증 회사 소속이고 인증 서류 관리 leaf가 있음 | 기존 회사 이어쓰기만 | 자기 소속을 유지한 채 그 회사를 인증하며 별도 구성원 검토 case를 만들지 않는다. |
| 다른 회사의 활성 소속이 있거나 기존 회사 소속이지만 인증 권한이 없음 | 허용 선택 없음 | 현재 등록을 확정할 수 없다. |

활성 소속이 없는 외부 인증자가 기존 회사 이어쓰기를 고르면, 기존 회사가 인증 상태로 바뀌고 인증자에게 관리자 소속이 추가된다. 기존 구성원은 즉시 요청된 `in-place member review`에서 검토한다. 이 case에는 7일 최초 보호 기한과 수동 설정 이전 선택이 없다.

새 인증 회사 만들기를 고르면 다음 문서의 중심인 cross-company case가 시작된다.

## cross-company 7일 보호와 합치기 신청

새 인증 회사는 공식 기준이 되지만, 기존 미인증 회사는 source로 연결한 채 처음 7일 동안 보호한다. 7일은 소유권에 관한 법적 기간이 아니라 기존 회사 구성원이 Mate 안에서 검토 기회를 사용할 수 있게 하는 제품 기간이다.

source 회사의 활성 구성원 중 `회사 합치기 신청` leaf를 가진 사람만 마감 시각 **전**에 검토를 요청할 수 있다. 신청 전에는 인증 회사가 구성원 검토나 거절을 바로 확정할 수 없다.

```mermaid
stateDiagram-v2
    [*] --> REVIEW_PENDING: 새 인증 회사 생성, source 7일 보호
    REVIEW_PENDING --> REVIEW_PENDING: source가 기한 전에 합치기 검토 요청
    REVIEW_PENDING --> CLEANUP_PENDING: 요청 없이 7일 만료
    REVIEW_PENDING --> FINALIZED: 모든 검토를 마치고 합치기 확정
    REVIEW_PENDING --> REJECTED: 인증 회사가 요청을 거절
    REJECTED --> APPEAL_SUBMITTED: source가 3일 안에 이의제기
    REJECTED --> CLEANUP_PENDING: 이의 없이 3일 만료
    APPEAL_SUBMITTED --> CLEANUP_PENDING: 운영자가 인증 회사 유지
    APPEAL_SUBMITTED --> REVIEW_PENDING: 운영자가 회사 재검토 요구
    APPEAL_SUBMITTED --> VERIFICATION_CANCELLED: 운영자가 인증 취소·source 복구
    CLEANUP_PENDING --> CLEANUP_COMPLETED: 문서 purge와 소유 데이터 정리 완료
```

`REVIEW_PENDING`은 신청 전과 신청 후에 같은 status를 사용하고, `reviewRequestedAt` 유무로 구분한다. source가 신청한 뒤 인증 회사가 원래 기한까지 답하지 않아도 case를 자동 취소하거나 source를 자동 복구하지 않는다. 이 경우는 `인증 회사 응답 지연`이라는 운영 심사 사유가 된다.

## 인증 회사의 구성원 검토

cross-company에서는 source가 신청한 뒤에만, in-place에서는 case 생성 즉시 검토가 열린다.

### 누가 검토하는가

- cross-company: 인증 회사의 활성 구성원 중 `회사 합치기 승인·거절` leaf를 가진 사람이 검토한다.
- in-place: 같은 leaf를 가진 최초 인증자만 일반 구성원 결정과 최종화를 수행한다.
- 새 대표자 선택에 별도 승인이 필요한 경우에는 현재 인증 회사의 활성 대표자 직급 구성원 중 합치기 검토 leaf를 가진 사람이 승인한다.

화면의 `ADMIN` 배지만으로 검토 권한을 추정하지 않는다. 합치기 검토 leaf와 case 유형의 actor 제한을 함께 확인한다.

### 빠른 승인과 편집 승인

case가 만들어질 때 당시 source의 활성 구성원을 검토 대상 snapshot으로 잡는다. 일반 구성원은 source 직급 이름과 VIEWER 권한을 기본안으로 가진다. source 대표자는 자동 기본안을 만들지 않고 대표자 여부·직급·권한을 명시적으로 정해야 한다.

검토자는 한 명, 선택한 여러 명 또는 같은 source 직급을 가진 구성원들을 묶어 승인·거절할 수 있다.

| 검토 방식 | 확정되는 값 | 추가로 필요한 reviewer 권한 |
| --- | --- | --- |
| 일반 구성원 빠른 승인 | source 직급 이름을 인증 회사의 일반 직급으로 사용하고 VIEWER 권한 적용 | 합치기 검토 leaf |
| 직급 편집 후 승인 | 인증 회사의 기존 일반 직급 또는 새 일반 직급 이름 | `팀원 정보 편집` leaf |
| 권한 편집 후 승인 | preset + 추가 leaf의 최종 집합 | VIEWER보다 넓으면 `팀원 권한 변경` leaf, 그리고 reviewer가 실제로 가진 집합 안에서만 가능 |
| 대표자로 승인 | 대표자 시스템 직급 + ADMIN 전체 leaf | reviewer가 실제 모든 leaf를 가진 회사 관리자여야 함 |
| 거절 | 해당 source 구성원을 새 인증 회사에 옮기지 않음 | 합치기 검토 leaf |

여러 명을 한 번에 결정할 때 한 명이라도 직급·권한 규칙을 만족하지 않으면 그 묶음 전체를 저장하지 않는다. 결정이 바뀔 때마다 case revision이 올라가므로 오래된 화면의 다음 요청은 거절된다.

### 대표자 선택 승인

인증 회사에 활성 대표자 직급 구성원이 이미 있는데 source 구성원을 새 대표자로 선택하면, 현재 대표자의 별도 승인이 필요하다. 승인에는 선택한 대표자 후보 집합과 case revision을 함께 묶는다. 후보 결정이 바뀌면 예전 승인을 재사용할 수 없다.

현재 구현에서 인증 회사의 활성 대표자가 0명인 경우에는 이 별도 승인이 필요하지 않다. 이때 merge 검토가 복수 source 구성원을 대표자로 선택하는 것도 코드와 테스트에서 허용된다. 반대로 일반 소속 신청·초대는 활성 대표자가 이미 있으면 새 대표자 승인을 막는다. 두 계약을 하나로 추정하지 않는다.

### 수동 설정

cross-company에서는 인증 회사의 검토자가 source의 다음 수동 관리 값을 `TRANSFER` 또는 `SKIP`으로 결정한다.

- 사용자가 확인한 회사 업종
- 관리자가 직접 입력한 시공능력 값
- 관리자가 직접 입력한 인증 값
- 공고 관심 금액대

이 결정을 하려면 `회사 정보 수정` leaf가 필요하다. `TRANSFER`는 allowlist에 포함된 현재값만 복사하고, 인증 회사에 같은 자연키 값이 있으면 기존 값을 유지한다. source의 모든 데이터나 외부 수집 원문을 통째로 덮어쓰는 기능이 아니다.

in-place case는 회사가 같으므로 이 선택이 `NOT_APPLICABLE`이다.

## 최종 합치기

다음 조건을 모두 만족해야 finalization할 수 있다.

- source가 검토를 요청한 상태다. in-place는 생성 때 이미 요청 상태다.
- 모든 구성원 결정이 `APPROVED` 또는 `REJECTED`다.
- cross-company 수동 설정 결정이 `TRANSFER` 또는 `SKIP`이다.
- 기존 대표자 승인이 필요한 대표자 후보 집합이면 현재 revision에 맞는 승인이 있다.
- 최종화 actor가 해당 case의 유효한 합치기 검토자다.

cross-company finalization은 한 transaction에서 다음을 함께 확정한다.

- 승인 구성원: source 소속을 `LEFT`로 끝내고 인증 회사에 선택한 직급·leaf로 새 활성 소속을 만든다.
- 거절 구성원: 인증 회사 소속을 만들지 않고 source 소속을 종료한다.
- `TRANSFER`를 고른 수동 설정: 허용된 현재값을 인증 회사에 복사한다.
- source의 대기 초대와, 이동한 계정을 대상으로 한 인증 회사의 충돌 초대: 취소한다.
- source 회사: soft delete하고 사업자 identity의 source 연결을 제거한다.
- case: 실제 이전 인원 수와 완료 시각을 남기고 `FINALIZED`로 바꾼다.

in-place finalization은 승인한 기존 소속의 직급·권한을 같은 회사 안에서 바꾸고, 거절한 기존 소속은 `REMOVED`로 끝낸다. 최초 인증자 소속은 검토 대상 snapshot에서 제외되어 회사에 관리자가 남는다.

중요한 지원하는 동작과 제약가 있다. 성공한 review finalization은 `FINALIZED`로 끝나며 현재 Backend `main`에서는 그 경로가 `CLEANUP_PENDING` job을 만들지 않는다. 아래 비동기 cleanup은 보호 기회를 사용하지 않은 source, 거절 후 이의가 없는 source, 또는 운영자가 인증 회사 유지를 판정한 source를 정리하는 별도 종료 경로다. 모든 `FINALIZED` case가 나중에 `CLEANUP_COMPLETED`가 된다고 쓰면 현재 계약과 다르다.

## 거절과 이의제기

인증 회사 검토자는 신청된 cross-company case를 사유와 함께 거절할 수 있다. 거절 시점부터 현재 3일의 이의제기 기한이 열린다.

- source의 활성 구성원 중 `이의제기 제출` leaf를 가진 사람만 기한 전에 이의제기할 수 있다.
- 이의제기는 case를 `APPEAL_SUBMITTED`로 바꾸고 revision을 올린다.
- 문의는 이의제기와 별도다. 보호·검토·거절·이의 상태에서 허용될 수 있지만, 문의만으로 case status가 바뀌지는 않는다.
- 이의제기 없이 3일이 끝나면 인증 회사를 유지하고 source cleanup을 시작할 수 있다.

## 운영 판정과 제한된 복구

Mate 관리자가 처리하는 운영 심사 사유는 둘이다.

| 심사 사유 | 뜻 | 허용 판정 |
| --- | --- | --- |
| 이의제기 접수 | 거절된 source가 기한 안에 이의를 제출함 | 인증 회사 유지, 회사 재검토 요구, 인증 취소와 source 복구 |
| 인증 회사 응답 지연 | source가 검토를 요청했지만 결정 기한까지 인증 회사가 응답하지 않음 | 인증 회사 유지, 회사 재검토 요구 |

응답이 늦었다는 사실만으로 공식 인증을 취소하지 않는다. `인증 취소와 source 복구`는 현재 정책과 코드에서 `APPEAL_SUBMITTED` 사건에만 허용된다.

운영자가 회사 재검토를 요구하면 case를 다시 `REVIEW_PENDING`으로 만들고 판정 시점부터 7일의 새 응답 기한을 준다. 기존 검토 요청 사실은 유지되므로 인증 회사 검토가 다시 열린다.

운영자가 인증을 취소하고 source를 복구하면 다음을 한 transaction에서 처리한다.

- 인증 회사의 활성 소속과 대기 초대를 종료한다.
- 인증 회사를 soft delete한다.
- 사업자 identity를 `UNVERIFIED`로 바꾼다.
- `verified company` 연결과 인증 문서 근거 연결을 지우고, 기존 source를 다시 `unverified company`로 연결한다.
- case를 `VERIFICATION_CANCELLED`로 바꾼다.

이 복구는 source 회사 자체가 아직 보호되어 있다는 전제의 제한된 판정이다. 일반 사용자가 언제든 누르는 undo가 아니며, cleanup이 시작되어 source 문서와 소유 데이터가 정리된 뒤의 원상 복구를 보장하지 않는다.

운영 판정은 actor, 사유, 사용자 응답, 기대 revision과 멱등 키를 저장한다. 같은 actor와 멱등 키로 내용이 다른 판정을 보내면 충돌한다.

## 비동기 cleanup

cleanup은 다음 경우에 시작된다.

- source가 최초 7일 안에 합치기 검토를 요청하지 않았다.
- 인증 회사가 거절했고 source가 3일 안에 이의제기하지 않았다.
- 운영자가 이의제기 또는 응답 지연 사건에서 인증 회사를 유지하기로 판정했다.

cleanup 시작 transaction은 먼저 되돌리기 어려운 사용자 상태를 명시적으로 바꾼다.

- source의 활성 구성원에게 알림을 남긴다.
- source의 활성 소속을 `REMOVED`로 끝내고 대기 초대를 취소한다.
- 사업자 identity에서 source 연결을 제거한다.
- source 회사의 일부 직접 정보 값을 비우고 회사를 soft delete한다.
- source 문서를 `DELETED`와 purge 대기 상태로 바꾼다.
- case를 `CLEANUP_PENDING`으로 바꾸고 cleanup job을 만든다.

그 뒤 두 worker가 느린 정리를 이어간다.

```mermaid
flowchart TD
    A["cleanup 시작 transaction"] --> B["source 사용 중지·문서 purge 예약"]
    B --> C["문서 purge worker"]
    C -->|"아직 미완료"| D["cleanup job 재시도 시각 저장"]
    D --> C
    C -->|"모든 source 문서 PURGED"| E["회사 소유 데이터 allowlist 정리"]
    E --> F["case CLEANUP_COMPLETED"]
```

cleanup job은 한 worker만 처리하도록 lease를 잡고, 문서 purge가 끝나지 않았거나 실행 중 예외가 나면 DB에 다음 시도 시각을 남긴다. Backend 재시작이나 worker 실패가 source 회사를 정상 상태로 되돌리지는 않는다. 저장된 `CLEANUP_PENDING` 상태에서 재시도한다.

후속 purge는 회사 profile의 허용된 소유 데이터, 소속 신청과 초대 세부 데이터를 정리한다. 합치기 case 이력과 외부 수집 원문 전체를 무차별 삭제하는 작업은 아니다.

## 변하지 않아야 하는 규칙

- 인증 충돌만으로 기존 미인증 회사를 즉시 물리 삭제하지 않는다.
- cross-company 검토는 source의 기한 내 신청 전에는 열리지 않는다.
- 일반 구성원 빠른 승인은 source 직급 이름과 VIEWER를 기본으로 한다.
- source 대표자는 자동 승인하지 않고 대표자·직급·권한을 명시적으로 정한다.
- 구성원 결정, 수동 설정 결정과 필요한 대표자 승인이 모두 끝나기 전에는 finalization하지 않는다.
- review·판정 요청은 현재 case revision과 맞아야 한다.
- 응답 지연만으로 인증 취소·source 복구를 허용하지 않는다.
- cleanup 시작과 느린 문서·소유 데이터 삭제를 한 긴 HTTP transaction으로 묶지 않는다.

## 역할과 책임의 경계

| 주체 | 책임 | 책임이 아닌 것 |
| --- | --- | --- |
| source 구성원 | 합치기 신청 leaf가 있으면 7일 안에 검토를 요청하고, 이의 leaf가 있으면 거절 뒤 이의를 제출한다. | 인증 회사의 구성원별 최종 직급·권한을 확정하지 않는다. |
| 인증 회사 reviewer | 합치기 검토 leaf 범위에서 구성원을 승인·거절하고, 자신의 추가 leaf 범위에서 직급·권한·수동 설정을 편집한다. | 자신이 갖지 않은 권한을 이전 구성원에게 부여하지 않는다. |
| 현재 대표자 | 새 대표자 후보가 생길 때 현재 revision의 후보 집합을 별도로 승인한다. | 구성원 전체 검토를 대표자 직급만으로 자동 수행하지 않는다. 합치기 검토 leaf가 필요하다. |
| Mate 관리자 | 이의제기와 응답 지연의 근거를 보고 허용된 운영 판정을 감사 이력과 함께 남긴다. | 단순 응답 지연만으로 인증을 취소하지 않는다. |
| Backend | 회사·case·소속을 잠그고 revision, actor leaf, finalization 원자성, cleanup lease와 재시도를 집행한다. | Web 화면의 버튼 상태나 구현자의 설명을 사실 원천으로 삼지 않는다. |
| cleanup worker | 예약된 문서 purge 완료를 기다린 뒤 허용된 source 소유 데이터를 정리한다. | 실패 시 source를 자동 복구하거나 사건 이력을 지우지 않는다. |

## 지원하는 동작과 제약

현재 Backend에서 확인되는 것은 두 충돌 선택, cross-company와 in-place case, 7일 보호, source 신청, 구성원 1명·선택 목록·source 직급 단위 결정, 편집 승인, 수동 설정 결정, 대표자 승인, 거절, 3일 이의제기, 문의, finalization, 운영 판정, 제한된 인증 취소·source 복구와 lease 기반 cleanup이다.

현재 계약으로 가정하지 않는 것은 다음과 같다.

- 7일 또는 3일을 법적 소유권 판단 기간으로 보는 해석
- 검토 요청 뒤 응답 기한이 지나면 자동으로 인증을 취소하는 기능
- cleanup이 시작된 뒤 모든 source 데이터와 문서를 완전 복원하는 일반 undo
- 성공한 `FINALIZED` case를 현재 cleanup worker가 자동으로 `CLEANUP_COMPLETED`로 옮기는 흐름
- 일반 사용자용 Web 참고 구현에 Mate 관리자 분쟁 판정 화면까지 포함되어 있다는 가정

## 관련 문서

- [회사 소속과 직급](membership-and-positions.md)
- [회사 권한](permissions.md)
- [회사 병합과 분쟁 수명주기 결정](../../decisions/ADR-0012-company-merge-and-dispute-lifecycle.md)
- [인증·미인증 회사 등록 결정](../../decisions/ADR-0010-verified-and-unverified-company-registration.md)
- [Mate 핵심 용어집](../../overview/terminology.md)

# ADR-0012 회사 병합과 분쟁을 수명주기로 관리

## 상태

Accepted

## 맥락과 문제

사업자번호로 만든 미인증 회사가 이미 있는데 다른 사용자가 공식 사업자등록증명으로 같은 사업자를 인증할 수 있다. 이때 기존 회사를 즉시 새 인증 회사에 덮어쓰거나 삭제하면 다음 정보가 손실될 수 있다.

- 기존 구성원의 소속과 직급
- 회사가 직접 확인한 업종·시공능력·인증 정보
- 공고 관심 금액대 같은 수동 설정
- pending 초대와 회사 문서
- 누가 어떤 근거로 인증과 병합을 결정했는지에 대한 이력

반대로 충돌을 무기한 방치하면 같은 사업자 identity에 인증 회사와 미인증 회사가 계속 공존하고, 사용자는 어느 회사를 사용해야 하는지 알기 어렵다. 기한 경과, 거절, 이의제기와 잘못된 인증 취소를 각각 다른 상태로 관리해야 한다.

## 용어

- **verified company**는 공식 문서 확인을 거쳐 현재 사업자 identity의 기준이 된 인증 회사다.
- **source company**는 같은 사업자번호로 먼저 존재해 병합 또는 정리 검토의 대상이 된 미인증 회사다.
- **merge case**는 두 회사와 구성원 검토, 기한, 결정 revision과 종료 결과를 연결하는 사건 기록이다. 단순한 DB 행 중복 제거가 아니다.
- **review**는 source 구성원을 승인·거절하고, 승인할 직급·권한과 수동 설정 이전 여부를 결정하는 단계다.
- **finalization**은 완료된 검토 결정을 한 transaction에서 실제 소속과 설정에 반영하는 단계다.
- **cleanup**은 source 회사를 종료하고 문서·소유 데이터를 별도 작업으로 정리하는 단계다.
- **dispute**는 인증·소유 또는 병합 결정에 대한 이의제기와 응답 기한 경과를 운영자가 판정하는 절차다.

## 검토한 대안

### 인증 성공 즉시 기존 회사를 자동 삭제한다

상태는 빨리 단순해지지만 기존 구성원과 수동 설정을 검토하거나 잘못된 인증을 되돌릴 보호 기간이 없다. 선택하지 않았다.

### 기존 미인증 회사를 항상 제자리에서 인증한다

회사 ID와 기존 데이터는 유지되지만, 외부 인증자가 기존 구성원 전체의 권한을 자동 인수하거나 기존 회사가 인증자에게 강제로 넘어갈 수 있다. 사용자의 소속과 허용된 선택에 따라 경로를 나눈다.

### 사용자 응답 기한이 지나면 인증을 자동 취소한다

응답 지연만으로 공식 확인을 통과한 인증을 잘못됐다고 판단할 근거가 되지 않는다. 기한 경과는 운영 심사 사유가 될 수 있지만 자동 취소 사유로 사용하지 않는다.

### 병합과 정리를 한 HTTP transaction에서 모두 수행한다

구성원·설정 반영은 원자적으로 끝낼 수 있지만 객체 저장소 문서 삭제까지 기다리면 긴 transaction과 불명확한 재시도가 생긴다. finalization과 비동기 cleanup을 구분한다.

## 결정

### 도메인 정책

#### 충돌 등록 경로

인증 등록이 기존 미인증 회사와 충돌하면 허용된 사용자에게 다음 선택을 제시한다.

1. **기존 회사 이어서 사용**: 기존 미인증 회사 ID를 인증 상태로 전환한다.
2. **새 인증 회사 만들기**: 새 verified company를 만들고 기존 회사를 source company로 보호하는 cross-company merge case를 시작한다.

기존 회사에 이미 소속되어 있고 문서관리 권한이 있는 사용자가 첫 번째 경로를 고르면 자기 소속을 유지한 채 제자리에서 인증한다. 기존 회사 외부의 인증자가 첫 번째 경로를 고르면 인증자 관리자 소속을 추가하고 같은 회사 안의 기존 구성원을 검토하는 in-place member review case를 만든다.

두 번째 경로는 verified company와 source company를 함께 보존하고 현재 구현 기준 7일의 최초 보호 기한을 둔다. 이 기간은 소유권에 관한 법적 기간이 아니라 Mate가 기존 회사 검토 기회를 보장하기 위한 제품 정책이다.

#### 검토와 편집 후 승인

cross-company case에서는 source 회사의 권한 있는 구성원이 보호 기한 안에 merge review를 요청해야 verified company의 검토가 열린다. in-place case는 생성 시점부터 검토 요청 상태다.

reviewer는 source 구성원을 각각 승인하거나 거절한다.

- 일반 구성원은 기존 직급 이름과 VIEWER 권한을 기본안으로 빠르게 승인할 수 있다.
- 필요하면 target 직급·대표자 여부·permission preset·추가 leaf를 편집한 뒤 승인한다.
- source 대표자는 자동 승인하지 않고 대표자 여부와 권한을 명시적으로 결정한다.
- source 회사의 수동 설정은 `TRANSFER` 또는 `SKIP`을 결정한다.
- verified company에 기존 대표자가 있는데 새 대표자도 선택하면 현재 대표자의 별도 승인이 필요하다.

모든 구성원 결정, 수동 설정 결정과 필요한 대표자 승인이 끝나기 전에는 finalization하지 않는다. revision을 사용해 오래된 화면의 결정을 거부한다.

finalization은 승인된 구성원의 소속·직급·leaf 권한을 verified company에 반영하고, 선택한 수동 설정을 이전한다. cross-company case에서는 관련 pending 초대를 취소하고 source 회사를 종료하며 사업자 identity의 source 연결을 제거한다. 모든 검토 결과와 실제 반영 인원 수를 case에 남긴다.

#### 거절, 이의제기와 운영 판정

verified company가 cross-company review를 거절하면 현재 구현 기준 3일의 이의제기 기간을 둔다. 이의제기 없이 기간이 끝나면 verified company를 유지하고 source cleanup을 시작한다.

이의제기가 접수되면 운영자는 근거, 사용자 응답과 case revision을 확인하고 다음 중 하나를 판정한다.

- verified company를 유지하고 source cleanup을 시작한다.
- 회사 review를 다시 요구하고 새 응답 기한을 부여한다.
- 인증을 취소하고 source company를 사업자 identity의 미인증 기준 회사로 복구한다.

복구 판정은 현재 코드에서 이의제기 접수 사건에만 허용한다. verified company의 활성 소속과 pending 초대를 종료하고 verified company를 soft delete한 뒤, 사업자 identity를 `UNVERIFIED + source company`로 되돌린다. 모든 시점에서 가능한 일반 undo 기능으로 해석하지 않는다. cleanup이 이미 시작되어 source 데이터와 문서를 정리한 뒤의 복원을 현재 구현이 보장한다고 주장하지 않는다.

#### 응답 기한 경과

source가 review를 요청했지만 verified company가 기한까지 응답하지 않으면 case를 자동 취소하거나 source 회사를 자동 복구하지 않는다. 응답 지연은 `verified company response overdue` 운영 심사 사유가 된다.

이 사유에서 운영자는 verified company 유지 또는 회사 review 재요구를 선택할 수 있다. 현재 정책은 응답 지연만을 근거로 `인증 취소와 source 복구`를 허용하지 않는다.

source가 최초 보호 기한 안에 review 요청 자체를 하지 않았거나, 거절 뒤 이의제기를 하지 않은 경우에는 기한 후 verified company를 유지하고 cleanup을 시작할 수 있다. 이는 "늦게 답했으니 인증 취소"가 아니라, 보호 기회가 사용되지 않은 source를 정리하는 정책이다.

#### Cleanup

cleanup 시작은 source 회사의 활성 소속과 pending 초대를 종료하고, 사업자 identity의 source 연결을 제거하며, source 회사를 soft delete한다. 회사 문서는 기존 purge worker가 삭제하도록 예약한다.

후속 cleanup job은 lease와 재시도 시각을 DB에 저장한다. 문서 purge가 끝난 뒤에만 남은 source 소유 데이터를 정리하고 case를 `CLEANUP_COMPLETED`로 닫는다. worker 실패나 서버 재시작이 source를 정상 회사로 되돌리지는 않으며, 저장된 상태에서 재시도한다.

### 지원하는 동작과 제약

Backend는 cross-company와 in-place member review를 별도 case type으로 저장한다. 구성원 빠른 승인, 편집 후 승인, 수동 설정 결정, 대표자 승인과 finalization을 case revision 아래 처리한다.

분쟁 조회는 이의제기 접수와 review 요청 후 응답 기한 경과를 서로 다른 운영 사유로 구분한다. 운영 판정 요청은 idempotency key와 request digest를 저장하며, 같은 key에 다른 판정을 보내면 충돌로 처리한다.

Web 참고 구현은 일반 사용자용 merge case 조회·요청·구성원 검토·편집 후 승인·거절·finalization 화면을 제공한다. 운영자 분쟁 판정 화면까지 이 저장소가 제공한다고 가정하지 않는다.

## 결과와 trade-off

좋아지는 점:

- 인증 직후 기존 회사를 지우지 않아 구성원과 수동 설정을 검토할 수 있다.
- 빠른 승인과 편집 후 승인을 함께 제공해 단순한 구성원은 빠르게, 예외는 명시적으로 처리한다.
- finalization의 원자 변경과 문서 cleanup의 재시도 가능한 비동기 작업을 분리한다.
- 이의제기와 단순 응답 지연을 다른 운영 사유로 다뤄 자동 인증 취소를 막는다.
- 잘못된 인증을 취소하고 보호된 source identity로 돌아가는 제한된 복구 경로가 있다.

감수하는 점:

- 검토 중에는 같은 사업자번호에 두 회사 행이 함께 존재할 수 있다.
- case, 구성원 결정, 대표자 승인, contact, 운영 판정과 cleanup job 상태가 추가된다.
- 보호 기한과 이의제기 기한을 사용자에게 정확히 설명하고 알림을 전달해야 한다.
- cleanup 시작 뒤에는 일반적인 원상 복구가 보장되지 않으므로 운영 판정 시점과 증거 보존이 중요하다.
- 회사·case·membership·문서 작업의 잠금 순서와 멱등 처리를 계속 유지해야 한다.

## 근거

- [회사 인증 충돌과 병합 수명주기 구현](https://github.com/mate-pjt/mate-backend/pull/70)은 두 충돌 선택, cross-company/in-place case, 구성원 review, finalization과 cleanup을 연결했다.
- [회사 등록 분쟁 운영 판정 구현](https://github.com/mate-pjt/mate-backend/pull/73)은 이의제기와 응답 기한 경과를 구분하고, 유지·재검토·제한된 인증 취소/복구 판정을 추가했다.
- [회사 병합 Web 참고 구현](https://github.com/mate-pjt/mate-web-reference/pull/8)은 빠른 승인, 편집 후 승인, 수동 설정과 최종 합치기 조건을 화면 흐름으로 검증했다.
- 현재 domain policy 테스트는 review 요청이 있는 응답 지연을 운영 심사 대상으로 만들고, 인증 취소/복구는 이의제기 사유에서만 허용함을 확인한다.

## 관련 문서

- [Mate 시스템 개요](../overview/system-overview.md)
- [Mate 핵심 용어](../overview/terminology.md)
- [회사 직급·leaf 권한과 관리자 불변식](ADR-0011-company-permissions-positions-and-admin-invariant.md)

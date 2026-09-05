# 회사 권한

> 회사 권한은 “이 구성원이 회사 안에서 어떤 한 가지 행동을 할 수 있는가”를 leaf 단위의 집합으로 저장하고 검사하는 계약이다.

## 사용자 상황부터 보기

같은 회사의 두 사람이 모두 화면에서 `VIEWER`로 보이더라도 할 수 있는 일은 다를 수 있다. 예를 들어 둘 다 회사 정보와 구성원 목록을 볼 수 있지만, 한 사람에게만 `직원 초대` leaf를 추가할 수 있다. 이 사람은 여전히 AGENT 최소 권한을 모두 갖춘 것은 아니므로 표시 등급은 `VIEWER`이지만 직원 초대는 할 수 있다.

반대로 `과장`, `팀장`, `대표자` 같은 직급 이름을 보고 API 접근을 허용하면 안 된다. 일반 직급은 회사가 정하는 호칭일 뿐이고, Backend는 요청한 행동에 해당하는 leaf가 실제 소속에 저장되어 있는지 확인한다.

## 다섯 개념을 먼저 구분한다

| 개념 | 쉬운 설명 | 보안 판단에 쓰는가 |
| --- | --- | --- |
| 직급(position) | `사원`, `과장`처럼 회사 안에서 부르는 이름 | 아니다. 대표자 시스템 직급에는 별도 불변식만 있다. |
| leaf permission | `직원 초대`처럼 실제 행동 하나의 권한 | 그렇다. API가 검사하는 원천이다. |
| UI category | 여러 leaf를 화면에서 찾기 쉽게 묶은 제목 | 아니다. 저장하거나 부여하는 권한이 아니다. |
| preset | VIEWER·AGENT·ADMIN 기본 묶음 | 선택을 시작할 때만 쓴다. 저장 후 원천은 leaf 집합이다. |
| 표시 role | 실제 leaf 집합을 세 등급으로 요약한 응답 값 | 아니다. 화면 요약과 비교 정책에 쓰지만 개별 API 허용은 leaf를 검사한다. |

## leaf와 화면 category

현재 회사 권한 catalog는 세 category와 열다섯 leaf로 구성된다. category 이름은 UI에서 권한을 찾기 쉽게 묶기 위한 한 단계 분류다. `직원 관리` category 전체를 한 권한처럼 부여하거나 검사하지 않는다.

### 회사 정보

| leaf code | 화면 이름 | 허용하는 행동 |
| --- | --- | --- |
| `COMPANY_INFORMATION_VIEW` | 회사 정보 조회 | 회사 기본 정보와 인증 상태를 조회한다. |
| `COMPANY_INFORMATION_EDIT` | 회사 정보 수정 | 회사가 직접 관리하는 정보를 수정한다. |
| `COMPANY_INFORMATION_REFRESH_REQUEST` | 회사 정보 최신화 요청 | 외부 기관의 최신 회사 정보를 다시 수집하도록 요청한다. |
| `COMPANY_INFORMATION_CHANGE_REVIEW` | 수집된 변경사항 반영·거절 | 새로 수집된 회사 정보 변경안을 반영하거나 거절한다. |
| `COMPANY_VERIFICATION_DOCUMENT_MANAGE` | 회사 인증 서류 제출·교체 | 회사 인증 문서를 제출하거나 교체한다. |

### 직원 관리

| leaf code | 화면 이름 | 허용하는 행동 |
| --- | --- | --- |
| `COMPANY_MEMBER_LIST_VIEW` | 구성원 목록 조회 | 구성원과 초대·소속 상태를 조회한다. |
| `COMPANY_MEMBER_INVITE` | 직원 초대 | 새 구성원을 이메일로 초대한다. |
| `COMPANY_MEMBERSHIP_REQUEST_REVIEW` | 소속 신청 승인·거절 | 기존 회사 합류 신청을 조회하고 승인·거절한다. |
| `COMPANY_MEMBER_PROFILE_EDIT` | 팀원 정보 편집 | 팀원의 회사 직급 같은 내부 정보를 바꾼다. |
| `COMPANY_MEMBER_PERMISSION_MANAGE` | 팀원 권한 변경 | 구성원의 leaf 권한 집합을 바꾼다. |
| `COMPANY_MEMBER_REMOVE` | 팀원 내보내기 | 구성원의 활성 소속을 종료한다. |
| `COMPANY_POSITION_MANAGE` | 직급 생성·이름 변경·삭제 | 회사 공용 일반 직급을 관리한다. |

### 회사 인증·합치기

| leaf code | 화면 이름 | 허용하는 행동 |
| --- | --- | --- |
| `COMPANY_MERGE_REQUEST` | 회사 합치기 신청 | 보호 중인 기존 회사에서 합치기 검토를 요청한다. |
| `COMPANY_MERGE_REVIEW` | 회사 합치기 승인·거절 | 인증 회사 쪽에서 합치기 case를 검토한다. |
| `COMPANY_APPEAL_SUBMIT` | 이의제기 제출 | 회사 인증·소유 또는 합치기 거절에 이의를 제기한다. |

catalog 응답에는 category와 leaf의 표시 순서, 이름, 설명, preset 구성이 함께 제공된다. 이 메타데이터는 화면 계약이지 category 기반 권한 검사 계약이 아니다.

## preset은 권한 선택의 출발점이다

현재 preset의 최소 집합은 다음과 같다.

| preset | 포함하는 leaf | 의미 |
| --- | --- | --- |
| VIEWER | `COMPANY_INFORMATION_VIEW`, `COMPANY_MEMBER_LIST_VIEW` | 회사와 구성원 목록을 보는 최소 집합 |
| AGENT | VIEWER 전체 + `COMPANY_INFORMATION_EDIT`, `COMPANY_INFORMATION_REFRESH_REQUEST`, `COMPANY_INFORMATION_CHANGE_REVIEW` | 회사 정보를 관리하고 외부 변경을 검토하는 최소 집합 |
| ADMIN | 현재 등록된 모든 회사 leaf | 모든 현재 회사 행동을 할 수 있는 전체 집합 |

모든 유효한 권한 집합은 VIEWER의 두 조회 leaf를 포함해야 한다. preset을 고른 뒤 추가 leaf를 더할 수 있지만, 최종 저장 값은 `AGENT + 추가 권한` 같은 문자열이 아니라 중복 없는 leaf 집합이다.

```mermaid
flowchart LR
    A["preset 선택"] --> C["기본 leaf 집합"]
    B["추가 leaf 선택"] --> D["최종 leaf 집합 검증"]
    C --> D
    D --> E["소속에 leaf별 저장"]
    E --> F["API는 필요한 leaf 검사"]
    E --> G["화면 role 계산"]
```

ADMIN은 고정된 과거 목록이 아니다. 현재 등록된 모든 leaf를 뜻한다. 새 leaf가 추가되면 ADMIN 전체 집합, 대표자 전체 권한, DB 허용 code와 관련 화면을 함께 맞춰야 한다.

## 표시 role은 실제 집합에서 다시 계산한다

응답의 `VIEWER`, `AGENT`, `ADMIN` role은 다음 순서로 계산한다.

1. 현재 모든 leaf를 포함하면 `ADMIN`
2. 그렇지 않고 AGENT 최소 leaf를 모두 포함하면 `AGENT`
3. 그 외의 유효한 집합이면 `VIEWER`

따라서 추가 권한이 상위 preset의 최소 권한을 모두 채우는 순간 표시 role이 올라간다. preset 이름을 영구 저장해 올리는 방식이 아니다.

| 실제 권한 예시 | 표시 role | 이유 |
| --- | --- | --- |
| VIEWER 두 leaf만 있음 | VIEWER | VIEWER 최소만 충족한다. |
| VIEWER + `직원 초대` | VIEWER | 유용한 추가 권한은 있지만 AGENT의 회사 정보 세 leaf를 모두 갖지 않았다. |
| VIEWER + AGENT의 회사 정보 세 leaf | AGENT | 선택을 VIEWER에서 시작했더라도 실제 집합이 AGENT 최소를 모두 포함한다. |
| AGENT + 여러 직원 관리 leaf, 단 한 leaf라도 전체 catalog에서 빠짐 | AGENT | ADMIN은 일부 관리 권한이 아니라 모든 현재 leaf다. |
| 현재 열다섯 leaf 전부 | ADMIN | 실제 전체 집합을 충족한다. |

표시 role이 같아도 실제 권한은 다를 수 있다. 화면에서 role 배지만 보고 `직원 초대`, `소속 신청 검토`, `합치기 검토`를 허용하면 안 된다.

## 대표자와 회사 관리자

대표자와 회사 관리자는 겹칠 수 있지만 같은 개념이 아니다.

- 대표자는 회사별 시스템 직급을 가진 구성원이다.
- 대표자 직급 구성원은 항상 현재 모든 leaf를 가져야 하므로 회사 관리자이기도 하다.
- 일반 직급 구성원도 모든 leaf를 가지면 회사 관리자다.
- 문서 OCR에서 읽은 회사 정보의 `대표자명`은 로그인 사용자의 대표자 직급과 관계없는 데이터다.

대표자 신청·초대·승인에는 일반 직급이나 별도 preset·추가 leaf를 입력하지 않는다. Backend가 대표자 시스템 직급과 ADMIN 전체 권한을 함께 적용한다.

## 누가 누구의 직급과 권한을 바꿀 수 있는가

변경자는 먼저 해당 행동 leaf를 가져야 한다.

- 권한 변경: `COMPANY_MEMBER_PERMISSION_MANAGE`
- 직급 변경: `COMPANY_MEMBER_PROFILE_EDIT`
- 내보내기: `COMPANY_MEMBER_REMOVE`

새로 부여하는 전체 권한은 변경자가 실제로 가진 leaf 집합의 부분집합이어야 한다. 비관리자는 다른 사람에게 ADMIN 전체를 줄 수 없다.

현재 일반 팀원 변경 정책은 actor와 target의 **계산된 표시 role**을 비교한다.

| 대상 | 현재 판정 | 현재 API의 실제 처리 |
| --- | --- | --- |
| actor보다 낮은 role의 일반 구성원 | 직접 변경 가능 | 필요한 행동 leaf, 부여 집합의 부분집합 조건과 관리자 불변식을 만족하면 즉시 저장한다. |
| actor와 같은 role의 일반 구성원 | 대상 승인 필요 | `TARGET_APPROVAL_REQUIRED` 오류로 중단하며 저장하지 않는다. |
| actor보다 높은 role의 일반 구성원 | 금지 | 권한 부족 오류로 중단한다. |
| 대표자 직급 구성원 | 회사 관리자는 대상 승인 필요, 비관리자는 금지 | 어느 경우에도 현재 일반 변경 API가 즉시 저장하지 않는다. |
| 낮은 role의 비관리자를 ADMIN으로 올리기 | 대상 승인 필요 | 회사 관리자가 요청해도 현재 일반 변경 API가 즉시 저장하지 않는다. |

여기서 `대상 승인 필요`는 승인 요청을 만들었다는 뜻이 아니다. 현재 구현은 분류 결과를 오류로 돌려 직접 변경을 막는 범위까지다. 동급 구성원이나 대표자가 승인하고 변경을 완료하는 별도 일반 팀원 workflow는 확인되지 않는다.

대표자 직급을 새로 지정하는 일반 직급 변경도 회사 관리자에게 `대상 승인 필요`로 분류되어 현재 API에서 완료되지 않는다. 기존 대표자 교체 기능이 이미 구현됐다고 해석하지 않는다. 회사 합치기 case 안의 대표자 선택·승인은 별도 계약이며 [회사 합치기와 분쟁](merge-and-dispute.md)에서 설명한다.

### 자기 권한 내리기

자기 권한은 일반 팀원 변경 API가 아니라 self-demotion 경로로만 줄일 수 있다.

- 현재 집합의 부분집합으로만 줄일 수 있고, 새 leaf를 추가할 수 없다.
- 결과가 여전히 ADMIN 전체이면 self-demotion으로 보지 않아 거절한다.
- 대표자가 내려오려면 같은 회사의 활성 일반 직급을 함께 지정해야 한다.
- 마지막 활성 관리자는 스스로 권한을 내릴 수 없다.

## 활성 관리자 최소 한 명 불변식

회사는 항상 현재 모든 leaf를 가진 활성 구성원을 최소 한 명 유지해야 한다.

```mermaid
flowchart TD
    A["권한 강등·self-demotion·탈퇴·내보내기 요청"] --> B["회사와 대상 소속 잠금"]
    B --> C["현재 활성 관리자 수 확인"]
    C -->|"대상이 마지막 관리자"| D["거절"]
    C -->|"다른 관리자가 남음"| E["변경 적용"]
    E --> F["활성 관리자 수 재확인"]
    F -->|"1명 이상"| G["transaction 완료"]
    F -->|"0명"| H["전체 변경 rollback"]
```

이 규칙이 막는 대표 행동은 다음과 같다.

- 마지막 관리자의 권한 강등
- 마지막 관리자인 대표자의 self-demotion
- 마지막 관리자의 회사 탈퇴
- 마지막 관리자를 다른 구성원이 내보내는 행동

이 불변식은 여러 소속 행의 현재 권한을 함께 세어야 하므로 Backend transaction이 주된 집행 경계다. DB는 회사 범위 직급, 대표자 시스템 직급, 알려진 permission code와 소속 상태를 제약하지만, `활성 관리자 수 >= 1`을 단일 constraint로 선언하지는 않는다. 새 쓰기 경로가 이 transaction 정책을 우회하면 안 된다.

## 역할과 책임의 경계

| 주체 | 책임 | 책임이 아닌 것 |
| --- | --- | --- |
| 회사 권한 관리자 | 자신이 가진 범위 안에서 구성원의 최종 leaf 집합을 선택한다. | 직급 이름이나 표시 role만 보고 권한을 추정하지 않는다. |
| 일반 구성원 | 부여된 leaf 범위에서 회사 기능을 사용하고, 필요하면 자기 권한을 줄인다. | 현재 없는 leaf를 self-demotion으로 추가하지 않는다. |
| 대표자 | 대표자 시스템 직급과 모든 현재 leaf를 함께 유지한다. | 회사 문서의 대표자명 데이터와 동일인임을 권한 모델만으로 증명하지 않는다. |
| Web UI | category, preset, 설명과 표시 role로 선택을 돕고 가능한 행동을 안내한다. | 버튼 숨김이나 category 선택을 보안 검사로 대신하지 않는다. |
| Backend | leaf catalog, 최소 집합, actor·target 정책, 회사 잠금과 관리자 불변식을 검증한다. | client가 보내는 role 이름을 실제 권한 원천으로 믿지 않는다. |

## 지원하는 동작과 제약

현재 Backend에서 확인되는 것은 leaf별 저장·검사, permission catalog 조회, preset으로 초기 집합 만들기, 실제 집합에서 role 계산, 낮은 대상의 직접 변경, self-demotion, 탈퇴·내보내기와 관리자 불변식이다.

다음은 현재 구현된 계약으로 쓰지 않는다.

- category 전체를 한 번에 부여하는 권한
- 직급별로 자동 상속되는 권한 묶음
- `ADMIN`, `AGENT`, `VIEWER` 문자열만 저장해 API를 허용하는 모델
- 동급·대표자 대상 변경의 승인 요청·수락·완료 workflow
- 새 leaf 추가 시 기존 ADMIN·대표자를 자동 보강하는 범용 migration 메커니즘

새 leaf를 도입할 때 필요한 모든 코드·DB·대표자 보강 작업은 별도 변경에서 명시적으로 맞춰야 한다.

## 관련 문서

- [회사 소속과 직급](membership-and-positions.md)
- [회사 합치기와 분쟁](merge-and-dispute.md)
- [회사 권한·직급과 관리자 불변식 결정](../../decisions/ADR-0011-company-permissions-positions-and-admin-invariant.md)
- [Mate 핵심 용어집](../../overview/terminology.md)

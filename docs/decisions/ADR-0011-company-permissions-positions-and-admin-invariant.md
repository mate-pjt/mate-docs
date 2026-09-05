# ADR-0011 회사 직급·leaf 권한과 관리자 불변식

## 상태

Accepted

## 맥락과 문제

회사 안의 `대표자`, `과장`, `입찰 담당자` 같은 호칭과 실제로 할 수 있는 행동은 같은 개념이 아니다. 직급 이름이나 `ADMIN`, `AGENT`, `VIEWER` 같은 큰 등급만 저장하면 다음 문제가 생긴다.

- 같은 직급 이름이 회사마다 다른 의미인데 전역 값처럼 취급될 수 있다.
- 새 기능 권한을 추가할 때 기존 등급의 의미가 불명확해진다.
- 화면에 보이는 등급만 보고 실제 API 권한을 잘못 허용할 수 있다.
- 마지막 관리자가 스스로 권한을 내려놓거나 퇴사해 회사가 관리 불능 상태가 될 수 있다.
- 한 관리자가 자신과 동급 또는 더 강한 구성원을 직접 바꿔 권한 분쟁을 만들 수 있다.

따라서 직급, 실제 권한, 편의 preset과 표시 등급을 분리하고 회사 단위의 불변식을 명시해야 한다.

## 용어

- **직급(position)**은 회사 안에서 공유하는 호칭이다. 일반 직급은 회사가 만들고 이름을 바꿀 수 있다.
- **leaf permission**은 API가 실제로 검사하는 가장 작은 행동 권한이다. 예를 들어 `직원 초대`, `팀원 권한 변경`, `회사 합치기 검토`가 각각 별도 leaf다.
- **permission preset**은 새 구성원의 권한 선택을 시작하기 위한 `ADMIN`, `AGENT`, `VIEWER` 기본 묶음이다.
- **표시 등급(role)**은 저장된 실제 leaf 집합에서 화면 응답용으로 계산한 요약이다. 보안 판단의 원본이 아니다.
- **대표자 position**은 각 회사에 하나씩 존재하는 변경 불가 system 직급이다. 문서에서 추출한 대표자명과 로그인 사용자의 대표자 position은 별개다.
- **활성 관리자**는 활성 소속이면서 현재 등록된 모든 company leaf permission을 가진 구성원이다.

## 검토한 대안

### `ADMIN`, `AGENT`, `VIEWER`만 저장한다

조회와 비교는 단순하지만 업무별 최소 권한을 표현할 수 없다. 등급 하나를 올리기 위해 불필요한 권한까지 주거나, 새 기능 추가 때 기존 등급이 조용히 강해질 수 있다.

### 직급 이름으로 권한을 결정한다

현업 표현은 자연스럽지만 `과장`이나 `팀장`의 권한은 회사마다 다르다. 이름 변경이 보안 변경이 되는 모델을 선택하지 않는다.

### 마지막 관리자 보호를 화면에서만 한다

여러 탭이나 동시 요청, 다른 API 경로가 화면 검사를 우회할 수 있다. Backend transaction이 현재 활성 관리자 수를 다시 확인해야 한다.

### 동급 관리자도 다른 동급 관리자를 즉시 변경하게 한다

운영은 빠르지만 상호 견제 없이 동급 사용자를 강등하거나 내보낼 수 있다. 직접 변경과 대상 승인이 필요한 변경을 구분한다.

## 결정

### 도메인 정책

#### 회사 범위 직급

모든 position은 한 회사에 속한다. 같은 이름을 다른 회사가 사용할 수 있지만, position ID는 다른 회사 소속에 지정할 수 없다.

각 회사에는 `대표자` system position이 정확히 하나 있다. 이 position은 이름 변경이나 삭제 대상이 아니다. 일반 custom position은 회사가 생성·이름 변경·soft delete할 수 있지만, 활성 구성원이 사용 중이면 삭제하지 않는다.

#### leaf 권한이 보안의 기준

구성원의 실제 권한은 leaf 집합으로 저장하고 검사한다. 모든 유효한 집합은 회사 정보 조회와 구성원 목록 조회라는 VIEWER 최소 권한을 포함한다.

`VIEWER`, `AGENT`, `ADMIN` preset은 입력 편의와 화면 표시를 위한 기준이다.

- VIEWER는 기본 조회 leaf를 제공한다.
- AGENT는 VIEWER에 회사 정보 편집·최신화·변경 검토 leaf를 더한다.
- ADMIN은 현재 등록된 모든 company leaf를 뜻한다.

저장 후에는 preset 이름이 아니라 leaf 집합이 기준이다. 표시 등급은 실제 집합이 ADMIN 전체를 포함하면 ADMIN, AGENT 최소를 포함하면 AGENT, 그 외에는 VIEWER로 계산한다. 따라서 표시 등급이 같아도 두 구성원의 추가 leaf는 다를 수 있다.

#### 대표자와 관리자 불변식

대표자 position의 구성원은 현재 등록된 모든 company leaf permission을 가져야 한다. 새 leaf가 추가되면 대표자와 ADMIN preset의 전체 집합에도 반영해야 한다.

회사는 항상 최소 한 명의 활성 관리자를 가져야 한다. 다음 행동으로 마지막 활성 관리자를 없앨 수 없다.

- 권한 강등
- 대표자의 self-demotion
- 회사 탈퇴
- 다른 구성원에 의한 내보내기

대표자와 관리자는 같은 말이 아니다. 대표자는 system position 불변식을 추가로 가지며, custom position의 구성원도 모든 leaf를 가지면 관리자다.

#### 누가 누구를 바꿀 수 있는가

변경 actor는 먼저 해당 행동의 leaf permission을 실제로 보유해야 한다. 새로 부여하는 권한 집합은 actor가 가진 leaf 집합의 부분집합이어야 하며, 비관리자가 ADMIN 집합을 부여할 수 없다.

현재 코드에서 확인되는 직접 변경 규칙은 다음과 같다.

| 대상과 actor의 표시 권한 관계 | 처리 |
|---|---|
| actor보다 낮은 대상 | 필요한 leaf와 부분집합 조건을 만족하면 직접 변경 가능 |
| actor와 동급인 대상 | 대상 승인 필요, 현재 직접 변경 API는 적용하지 않음 |
| actor보다 높은 대상 | 금지 |
| 대표자 대상 | 비관리자는 금지, 관리자는 대상 승인 필요 |

자기 권한 변경은 별도 self-demotion으로만 허용한다. 현재 집합에서 leaf를 제거하는 방향이어야 하고 새 leaf를 추가할 수 없으며, 대표자가 내려오려면 다른 custom position을 명시해야 한다. 마지막 관리자 불변식은 그대로 적용한다.

### 지원하는 동작과 제약

Backend의 `CompanyMembershipChangePolicy`가 actor·target·요청 집합을 분류하고, mutation service는 `DIRECT` 결과만 즉시 저장한다. `TARGET_APPROVAL_REQUIRED`는 현재 API 오류로 반환되며 같은 요청 안에서 변경을 확정하지 않는다. 즉, 동급이나 대표자 대상을 직접 변경하지 않는 규칙은 코드와 테스트에서 확인되지만, 일반 팀원 변경을 위한 별도 대상 승인 완료 workflow까지 구현됐다고 주장하지 않는다.

변경 transaction은 회사를 먼저 잠그고 대상 소속의 version을 확인한 뒤 관리자 수를 센다. 변경 후에도 활성 관리자가 한 명 이상인지 다시 확인한다. 이 불변식은 여러 행을 함께 보는 규칙이므로 현재 애플리케이션 transaction이 주된 집행 경계다. DB에는 position의 회사 범위, 회사별 대표자 position 하나, 알려진 permission code와 소속 lifecycle 제약이 있지만, "활성 관리자 한 명 이상" 자체를 선언하는 단일 constraint는 없다. 새 쓰기 경로는 반드시 같은 transaction 정책을 사용해야 한다.

## 결과와 trade-off

좋아지는 점:

- 직급 이름을 바꿔도 보안 권한이 조용히 바뀌지 않는다.
- API가 업무별 최소 leaf를 요구할 수 있다.
- preset을 사용하면서도 필요한 추가 권한을 세밀하게 부여할 수 있다.
- 대표자와 마지막 관리자 보호가 동시 변경에도 적용된다.
- 동급 또는 상위 권한 구성원을 한 요청으로 직접 바꾸지 않아 권한 탈취 위험을 낮춘다.

감수하는 점:

- position, permission 집합, preset과 표시 등급을 각각 이해해야 한다.
- 새 leaf를 추가할 때 enum, DB 허용 code, ADMIN 전체 집합, 대표자 보강과 화면 정의를 함께 갱신해야 한다.
- 활성 관리자 불변식이 애플리케이션 transaction에 의존하므로 우회 SQL이나 새 persistence 경로를 엄격히 제한해야 한다.
- 동급 변경의 실제 승인 workflow가 필요해질 수 있으며, 그 전에는 사용자가 직접 완료할 수 없는 변경이 있다.

## 근거

- [회사 권한·직급 기반 구현과 migration 테스트](https://github.com/mate-pjt/mate-backend/pull/64)는 회사별 position, leaf permission, preset과 대표자 전체 권한을 도입했다.
- [회사 소속과 팀원 변경 구현](https://github.com/mate-pjt/mate-backend/pull/68)은 actor/target 권한 비교, self-demotion과 마지막 관리자 보호를 실제 mutation 경로에 연결했다.
- [회사 온보딩·권한 Web 참고 구현](https://github.com/mate-pjt/mate-web-reference/pull/2)은 직급 선택과 leaf permission 편집을 등급 이름과 분리해 표현했다.
- 현재 `CompanyMembershipChangePolicy` 테스트는 더 높은 대상은 금지하고 동급 대상은 승인 필요로 분류하며, mutation service는 승인 필요 결과를 직접 저장하지 않는다.

## 관련 문서

- [Mate 시스템 개요](../overview/system-overview.md)
- [Mate 핵심 용어](../overview/terminology.md)

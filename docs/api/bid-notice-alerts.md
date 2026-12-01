# 공고 알림 관리 API

> 사용자가 "알림 받기"를 켠 공고를 등록·해제하고, 마이페이지 "알림 설정 공고" 화면에서 분류별 또는 전체로 관리하는 API를 설명한다. 실제 필드·오류 계약은 Backend의 Controller, response, 테스트와 테스트 서버 Swagger(`swagger-readonly/app.json`)가 기준이다.

## 1. 사용자가 해결하려는 문제

사용자는 관심 있는 공고에 알림을 걸어 두고, 그 공고에 정정·마감·개찰 같은 변화가 생기면 알림을 받는다. 알림을 걸어 둔 공고가 늘어나면 다음 질문이 생긴다.

```text
지금 알림을 받고 있는 공고는 무엇인가?
그중 정정됐거나, 마감됐거나, 개찰이 끝난 공고는 몇 개인가?
더 이상 필요 없는 공고의 알림은 어떻게 끄는가?
```

이 API는 **앞으로 받을 알림의 설정**을 다룬다. 이미 받은 알림 메시지를 지우는 받은 알림 삭제(`POST /api/v1/me/notification-deletions`)와는 별개의 기능이다.

## 2. endpoint

모든 요청은 로그인한 계정의 액세스 JWT를 `Authorization: Bearer`로 보낸다. 계정은 토큰에서만 정하며, 요청에 다른 계정 ID를 넣어도 무시한다.

| 목적 | 요청 | 응답의 중심 |
| --- | --- | --- |
| 알림 켜기 | `PUT /api/v1/me/bid-notice-alerts/{bidNoticeId}` | `active=true`와 이번 활성 주기의 시작 시각 |
| 알림 끄기 | `DELETE /api/v1/me/bid-notice-alerts/{bidNoticeId}` | `active=false`와 마지막 등록 시각 |
| 공고별 상태 | `GET /api/v1/me/bid-notice-alerts/{bidNoticeId}` | 상세 화면 버튼에 쓸 활성 여부 |
| 관리 목록 | `GET /api/v1/me/bid-notice-alerts?category=&page=&size=` | 분류별 또는 전체 목록과 분류별 건수 |

JSON 응답은 공통 응답 envelope의 `data`에 담긴다. 응답은 `Cache-Control: no-store`다.

## 3. 켜기와 끄기의 규칙

- 켜기는 사용자에게 공개된 공고만 가능하다. 없거나 미공개·삭제된 공고는 `404 C003`이다.
- 이미 켜진 공고를 다시 켜면 기존 시작 시각을 유지한다. 끈 뒤 다시 켜면 새 활성 주기가 시작된다.
- 끄기는 공고가 미공개이거나 삭제됐어도 가능하다. 등록한 적이 없거나 이미 꺼져 있어도 오류 없이 꺼진 상태를 돌려준다. 같은 요청을 반복해도 결과가 같다.
- 끌 때 처음 끈 시각만 기록하고, 등록 이력과 이미 받은 알림은 지우지 않는다.

## 4. 관리 목록

### 4.1 분류

알림을 켠 공고는 요청 시각 기준으로 **한 분류에만** 들어간다. 조건이 겹치면 아래 순서로 앞선 분류를 쓴다.

| 우선순위 | 분류 | 의미 |
| --- | --- | --- |
| 1 | `RESULT_COMPLETED` | 개찰 결과가 있음 |
| 2 | `CLOSED` | 마감됐거나 취소됨 |
| 3 | `CORRECTED` | 정정 또는 재입찰 공고 |
| 4 | `GENERAL` | 위에 해당하지 않는 진행 중 공고 |

### 4.2 분류별 조회와 전체 조회

- `category`를 지정하면 그 분류의 공고만 돌려준다.
- `category`를 생략하면 네 분류를 합친 **전체 목록**을 돌려준다. 화면의 "전체" 탭이 이 호출을 쓴다. 한 공고는 한 분류에만 속하므로 전체 목록에도 한 번만 나온다. 항목마다 `content[].category`로 분류를 표시하고, 응답 최상위 `category`는 `null`이다.
- 두 조회 모두 정렬은 **알림을 등록한 시각 최신순**(같으면 공고 ID 내림차순)이다.
- `page`는 0부터, `size`는 1~100이다(기본 0과 20). 마지막 페이지를 넘기면 `content`만 비고 건수는 유지된다.

### 4.3 건수

- `counts`는 요청한 분류와 관계없이 항상 다섯 숫자(`total`, `general`, `corrected`, `closed`, `resultCompleted`)를 준다. 화면의 탭 배지에 쓴다.
- `total`은 네 분류 건수의 합이다.
- `totalElements`는 요청한 분류의 건수다. 전체 조회에서는 `counts.total`과 같다.
- 목록과 건수는 같은 데이터베이스 시점에서 계산한다. 조회 도중 알림이 바뀌어도 둘이 서로 다른 시점을 가리키지 않는다.
- 사용자에게 공개되지 않았거나 삭제된 공고, 꺼진 알림, 다른 계정의 알림은 목록과 모든 건수에서 빠진다.

### 4.4 예시

전체 조회(`GET /api/v1/me/bid-notice-alerts`)의 응답 `data` 일부:

```json
{
  "content": [
    { "bidNoticeId": 77, "noticeName": "개찰 완료 공고", "category": "RESULT_COMPLETED", "registeredAt": "2026-08-28T13:00:00+09:00" },
    { "bidNoticeId": 76, "noticeName": "마감된 공고", "category": "CLOSED", "registeredAt": "2026-08-28T12:00:00+09:00" }
  ],
  "category": null,
  "page": 0,
  "size": 20,
  "totalElements": 4,
  "totalPages": 1,
  "counts": { "total": 4, "general": 1, "corrected": 1, "closed": 1, "resultCompleted": 1 }
}
```

## 5. 오류와 복구

| 상황 | 응답 | 화면의 다음 행동 |
| --- | --- | --- |
| 분류 값이 틀리거나 page·size 범위를 벗어남, 공고 ID가 양수가 아님 | `400` | 입력을 고친다 |
| 켜려는 공고가 없거나 미공개·삭제됨 | `404 C003` | 공고 상태를 다시 확인한다 |
| 인증 만료 | `401` | 다시 인증한다 |
| 처리 결과가 불확실함 | — | 같은 공고의 상태 `GET`으로 확인한다 |

## 함께 읽을 문서

- [입찰공고 공개 API](bid-notices.md)
- [입찰공고 도메인](../domain/bid/README.md)

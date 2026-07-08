# 공고 추천 MVP 진행 요약

## 지금까지 전체 중 어디까지 했나

공고 추천 MVP는 크게 보면 다음 순서로 진행 중이다.

```text
1. 나라장터 공고 원본 수집
2. 공고 기본 정보 저장/정규화
3. 업종 마스터 수집/관리
4. 공고별 업종/면허제한 수집
5. 참가가능지역 수집
6. 회사 프로필과 매칭
7. 내 회사 기준 추천 공고 제공
```

현재는 4번, 즉 `업종 마스터`와 `공고별 업종/면허제한 수집` 흐름까지 연결했다.

| 단계 | 내용 | 현재 상태 |
|---|---|---|
| 1 | 나라장터 공고 원본 수집 | 진행됨 |
| 2 | 공고 기본 정보 저장/정규화 | 진행됨 |
| 3 | 업종 마스터 수집/관리 | 진행됨 |
| 4 | 공고별 업종/면허제한 수집 | MAT-8까지 완료 |
| 5 | 참가가능지역 수집 | 다음 작업 |
| 6 | 회사 프로필과 매칭 | 예정 |
| 7 | 내 회사 기준 추천 공고 제공 | 예정 |

## 어떤 API를 호출하나

나라장터 API는 한 번만 호출해서 끝나는 구조가 아니다.
먼저 기준 데이터를 받고, 공고를 가져온 뒤, 공고번호와 공고차수로 후속 정보를 붙인다.

| 순서 | API operation | 가져오는 것 | 우리 처리 |
|---|---|---|---|
| 1 | `getIndstrytyBaseLawrgltInfoList` | 업종 코드/명 기준표 | 업종 마스터 저장 |
| 2 | `getBidPblancListInfoCnstwk` | 공사 공고 목록 | 공고 기본 정보 저장 |
| 3 | `getBidPblancListInfoLicenseLimit` | 공고별 업종/면허 조건 | 면허제한 저장 후 업종 색인 생성 |
| 4 | `getBidPblancListInfoPrtcptPsblRgn` | 공고별 참가가능지역 | 다음 작업 |
| 5 | `getBidPblancListInfoCnstwkBsisAmount` | 기초금액/가격 관련 정보 | 다음 작업 |

흐름으로 보면 다음과 같다.

```text
업종 기준표 API
-> industries 저장

공고 목록 API
-> bid_notices 저장

면허제한 API
-> bidNtceNo + bidNtceOrd 기준으로 공고와 연결
-> 업종 마스터와 매칭
-> bid_notice_industries 생성
```

## 원본 데이터는 흐름별로 어떻게 오나

회의에서는 원본 데이터를 이렇게 설명하면 된다.

### 1. 업종 기준표

먼저 업종 기준표를 가져온다.
이 데이터는 공고가 아니라 "나라장터에서 쓰는 업종 코드 사전"에 가깝다.

호출 API:

```text
getIndstrytyBaseLawrgltInfoList
```

응답은 대략 이런 목록 형태다.

```text
items
- indstrytyCd: 0002
- indstrytyNm: 건축공사업
- bsisLawNm: 건설산업기본법

- indstrytyCd: 0036
- indstrytyNm: 정보통신공사업
- bsisLawNm: 정보통신공사업법
```

우리는 여기서 업종 코드와 업종명을 `industries`에 저장한다.
이후 공고 면허제한에서 `건축공사업/0002` 같은 값이 오면 이 마스터와 매칭한다.

### 2. 공고 목록

그다음 공고 목록을 가져온다.
현재 1차는 공사 공고 기준으로 수집한다.

호출 API:

```text
getBidPblancListInfoCnstwk
```

응답은 기간 조건에 맞는 공고 목록으로 온다.

```text
items
- bidNtceNo: R25BK00934868
- bidNtceOrd: 000
- bidNtceNm: 부산광역시 해운대도서관 우동분관 내진보강 및 기타공사
- bsnsDivNm: 공사
- ntceInsttNm: 공고기관명
- dminsttNm: 수요기관명
- bidClseDt: 투찰마감일시
```

여기서 중요한 원본키는 `bidNtceNo + bidNtceOrd`다.
같은 공고번호라도 차수가 다르면 다른 공고 버전일 수 있기 때문에, 후속 API도 이 조합으로 연결한다.

### 3. 공고별 면허제한

공고 목록만으로는 이 공고에 어떤 업종/면허가 필요한지 알기 어렵다.
그래서 공고번호와 차수를 기준으로 면허제한 API를 다시 호출한다.

호출 API:

```text
getBidPblancListInfoLicenseLimit
```

요청 기준:

```text
bidNtceNo: 공고번호
bidNtceOrd: 공고차수
```

응답은 공고별 참가 자격 조건 목록으로 온다.

```text
items
- bidNtceNo: R25BK00934868
- bidNtceOrd: 000
- lmtGrpNo: 1
- lmtSno: 1
- lcnsLmtNm: 건축공사업/0002
- permsnIndstrytyList: 토목건축공사업/0003
- indstrytyMfrcFldList: -
```

이 예시는 `건축공사업`이 기본 조건이고, `토목건축공사업`도 대체 허용 업종이라는 뜻으로 본다.

그래서 검색 색인에는 둘 다 넣는다.

```text
bid_notice_industries
- 공고 / 건축공사업
- 공고 / 토목건축공사업
```

### 4. 참가가능지역과 기초금액

면허제한 다음에는 참가가능지역과 기초금액도 같은 방식으로 붙일 수 있다.

호출 API:

```text
getBidPblancListInfoPrtcptPsblRgn
getBidPblancListInfoCnstwkBsisAmount
```

둘 다 기본적으로 `bidNtceNo + bidNtceOrd` 기준으로 공고와 연결한다.

참가가능지역은 나중에 "우리 회사 지역으로 참여 가능한 공고인지" 판단할 때 필요하다.
기초금액은 가격 필터, 분석, 추천 정렬에 필요하다.

## 업종은 어떻게 보기로 했나

업종은 회사와 공고를 연결하는 기준값이다.

예를 들어 회사가 `전기공사업`을 가지고 있고, 어떤 공고가 `전기공사업`을 요구하면 이 공고는 그 회사의 추천 후보가 될 수 있다.

그래서 업종은 별도 마스터 데이터로 관리한다.

저장하는 주요 값은 다음 정도다.

```text
industries
- code: 나라장터 업종 코드
- name: 업종명
- category: 서비스에서 보여줄 대분류
- active: 현재 사용 여부
- source_payload_id: 원본 추적용
```

| 테이블 | 저장하는 것 | 왜 필요한가 |
|---|---|---|
| `industry_source_payloads` | 나라장터 업종 API 원문 | 재처리/디버깅/필드 변경 대응 |
| `industries` | 업종 코드, 업종명, 활성 여부 | 회사 프로필과 공고 조건을 연결하는 기준 |
| `industry_categories` | 서비스용 업종 대분류 | 필터 화면에서 업종을 보기 쉽게 묶기 위해 |
| `industry_category_mappings` | 업종과 대분류 연결 | 한 업종을 어떤 대분류에 보여줄지 관리 |

업종이 너무 많기 때문에 화면에서는 전체를 한 번에 보여주지 않는다.
우선은 대분류로 묶고, 사용자가 검색해서 좁히는 방식으로 가기로 했다.

## 업종 제한 / 면허제한은 뭔가

공고에는 "이 공고에 참여하려면 어떤 업종 또는 면허가 필요하다"는 조건이 있다.
이걸 우리는 `공고 면허제한`으로 본다.

나라장터에서는 `getBidPblancListInfoLicenseLimit` API로 가져온다.

대표 필드는 다음이다.

```text
bidNtceNo: 공고번호
bidNtceOrd: 공고차수
lmtGrpNo: 제한그룹번호
lmtSno: 제한순번
lcnsLmtNm: 면허제한명
permsnIndstrytyList: 허용업종목록
```

여기서 `제한그룹번호`, `제한순번`이 있어서 단순 업종 리스트만으로 끝나지 않을 수 있다.
즉 어떤 공고는 조건이 그룹 단위로 묶여 있을 수 있다.

다만 1차 MVP에서는 법적 참가 가능 여부를 완벽하게 판정하기보다, 추천과 필터에 필요한 업종 색인을 먼저 만든다.

## 어떻게 저장하고 매핑하나

Airflow는 나라장터 API를 호출해서 원문 JSON을 가져온다.
그리고 backend ingest API로 원문을 전달한다.

backend는 원문을 저장하고, 필요한 값만 정규화한다.

```text
나라장터 면허제한 원문
-> source payload에 원본 저장
-> 면허제한 그룹/항목 저장
-> 업종 마스터와 매칭
-> bid_notice_industries 색인 생성
```

| 단계 | 입력 | 저장/처리 | 결과 |
|---|---|---|---|
| 1 | 공고번호 + 공고차수 | 나라장터 면허제한 API 호출 | 면허제한 원문 JSON |
| 2 | 원문 JSON | source payload 저장 | 재처리 가능한 원본 |
| 3 | `lmtGrpNo`, `lmtSno`, `lcnsLmtNm` | 면허제한 그룹/항목 저장 | 공고별 조건 구조 보존 |
| 4 | `permsnIndstrytyList` | 업종 마스터와 매칭 | 공고-업종 연결 후보 |
| 5 | 매칭 결과 | `bid_notice_industries` 저장 | 필터/추천용 색인 |

`bid_notice_industries`는 공고와 업종을 연결하는 검색용 테이블이다.

예를 들면 다음과 같다.

```text
공고 A
-> 전기공사업 필요
-> 정보통신공사업 필요

bid_notice_industries
- 공고 A / 전기공사업
- 공고 A / 정보통신공사업
```

이 테이블이 있어야 나중에 사용자가 업종 필터를 걸거나, 회사 업종 기준으로 추천 공고를 빠르게 찾을 수 있다.

| 테이블 | 저장하는 것 | 역할 |
|---|---|---|
| `bid_notice_license_limit_source_payloads` | 공고별 면허제한 API 원문 | 원본 보존과 재처리 |
| `bid_notice_license_limit_groups` | 제한그룹번호 기준 조건 묶음 | 조건이 그룹 단위일 수 있어서 구조 보존 |
| `bid_notice_license_limits` | 제한순번, 면허제한명, 허용업종목록 | 공고가 요구하는 실제 면허/업종 조건 |
| `bid_notice_industries` | 공고와 업종의 연결 | 목록 필터와 추천 매칭을 빠르게 하기 위한 색인 |

## 실제 데이터는 어떻게 오나

샘플로 실제 API를 호출해보니 업종 마스터는 약 2,900개 정도가 내려왔다.
면허제한은 공고마다 0개, 1개, 여러 개가 올 수 있었다.

업종 마스터는 대략 이런 형태다.

```text
code: 0002
name: 건축공사업
baseLawName: 건설산업기본법
```

면허제한은 공고별로 이런 식으로 온다.

```text
bidNtceNo: R25BK00934868
bidNtceOrd: 000
lmtGrpNo: 1
lmtSno: 1
lcnsLmtNm: 건축공사업/0002
permsnIndstrytyList: 토목건축공사업/0003
```

이 경우 해석은 다음과 같다.

```text
건축공사업 또는 토목건축공사업이면 참여 후보
```

다른 샘플에서는 여러 그룹이 내려왔다.

```text
공고: R25BK00937461 / 000

그룹 1
- 금속창호ㆍ지붕건축물조립공사업/4991

그룹 2
- 토목공사업/0001
- 대체 허용: 토목건축공사업/0003
```

이 경우 검색 색인 후보는 다음처럼 만든다.

```text
bid_notice_industries
- 공고 / 금속창호ㆍ지붕건축물조립공사업
- 공고 / 토목공사업
- 공고 / 토목건축공사업
```

즉 상세한 조건식은 별도 면허제한 테이블에 보존하고, 목록 필터와 추천에는 업종 색인을 사용한다.

## 왜 원본을 저장하나

대안은 두 가지였다.

```text
대안 A: Airflow가 바로 필요한 값만 정리해서 저장
대안 B: Airflow는 원문만 보내고, backend가 저장/정규화
```

우리는 B로 갔다.

이유는 다음이다.

- 나라장터 필드 해석이 바뀌어도 원본으로 다시 처리할 수 있다.
- 정규화 로직을 backend 한 곳에서 관리할 수 있다.
- Airflow는 수집, 재시도, backfill에 집중할 수 있다.
- 일부 데이터가 실패해도 원본을 보고 재처리할 수 있다.

그래서 현재 책임은 이렇게 나눴다.

```text
Airflow
- 나라장터 API 호출
- 원문 JSON 수집
- 실패 시 retry
- backend로 원문 전달

Backend
- 원본 저장
- 업종/면허제한 정규화
- 공고-업종 색인 생성
- API 제공
```

| 구분 | Airflow가 하면 좋은 것 | Backend가 하면 좋은 것 |
|---|---|---|
| 나라장터 API 호출 | 적합 | 부적합 |
| retry/backfill | 적합 | 보조 |
| 원문 저장 요청 | 적합 | 저장 담당 |
| 도메인 정규화 | 부적합 | 적합 |
| 업종 매핑 | 부적합 | 적합 |
| 사용자 API | 부적합 | 적합 |

## 완료한 작업

Backend 쪽에서는 다음을 완료했다.

- 업종 마스터 저장/조회 기반
- 면허제한 원본 ingest API
- 면허제한 정규화 흐름
- Airflow가 수집할 공고 목록을 가져가는 internal API

Pipelines 쪽에서는 다음을 완료했다.

- 업종 마스터 수집 DAG
- 면허제한 수집 DAG
- backend target API 호출
- 나라장터 면허제한 API 호출
- backend ingest API로 원문 전달

## 다음에 해야 할 것

다음은 이 데이터를 실제 추천 기능에 연결하는 단계다.

우선순위는 다음이다.

1. 공고 목록/상세 API에 업종/면허제한 정보 노출
2. 참가가능지역 수집과 정규화
3. 회사 프로필에 보유 업종/지역 저장
4. 회사 기준 추천 후보 API 구현
5. 추후 첨부파일/AI 파싱으로 상세 자격조건 보강

## 회의에서 말할 핵심

지금까지는 공고 추천에 필요한 기준 데이터 중 업종과 공고별 면허제한 흐름을 먼저 정리했다.

업종은 마스터로 관리하고, 공고별 면허제한은 나라장터 원문을 저장한 뒤 backend에서 정규화한다.

Airflow는 수집과 재시도를 담당하고, backend는 원본 저장과 도메인 매핑을 담당하도록 나눴다.

다음 단계는 이 업종/면허제한 데이터를 공고 조회와 회사 기준 추천 API에 연결하는 것이다.

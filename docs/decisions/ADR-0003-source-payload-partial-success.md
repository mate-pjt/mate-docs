# ADR-0003 Source Payload 부분 성공 처리

## 상태

Accepted

## 배경

나라장터 API 한 페이지에는 여러 공고 item이 포함된다.

한 item에 필수키 누락이나 형식 오류가 있어도 나머지 정상 item까지 버리면 수집률이 낮아진다.

## 결정

개별 item 데이터 오류는 부분 성공으로 처리한다.

시스템 오류는 전체 실패로 처리한다.

## 상태 규칙

- 모든 item 성공: `PROCESSED`
- 일부 item 실패: `PARTIALLY_PROCESSED`
- DB/SQL/코드 오류: `FAILED`

`PROCESSED_WITH_ERRORS`는 과거 일반 공고 source payload에서 사용하던 이름이다. 상태명은 도메인 용어를 통일하기 위해 `PARTIALLY_PROCESSED`를 표준으로 사용한다.

## 추가 저장

실패 item은 별도 실패 테이블에 저장한다.

원본 JSON은 항상 source payload에 보존한다.

# Feature Notes

이 폴더는 Mate 기능의 업무 의미와 설계·운영 계약을 여러 저장소에서 재사용할 수 있도록 설명하는 공간이다.

작업 로그가 아니라 기능 해설서다.

## 기록 기준

기록한다:

- 기능의 목적
- 도메인/운영 문제가 무엇인지
- 요구사항을 어떻게 해석했는지
- 핵심 설계와 데이터 흐름
- 주요 선택지와 선택 이유
- 테스트 전략과 막으려는 리스크
- 운영/장애 고려
- 운영과 유지보수에서 반복해서 확인할 핵심 판단

기록하지 않는다:

- 파일별 변경 목록
- slice별 세부 작업 로그
- 테스트 명령 실행 로그
- Git diff로 충분히 알 수 있는 구현 세부사항

## 현재 기능 노트

- [나라장터 공고 수집부터 추천 데이터까지](data/nara-bid-collection-lifecycle.md)
- [개찰·낙찰 결과 수집](data/bid-result-collection.md)
- [지역 기준 데이터 파이프라인](data/region-reference-pipeline.md)
- [Bid Notice Query API](backend/bid-notice-query-api.md)
- [Source Payload Normalization](backend/source-payload-normalization.md)

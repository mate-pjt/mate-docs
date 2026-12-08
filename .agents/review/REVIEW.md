<!--
근거 요약 (초안, 2026-12-08)
- 지난 지적: `pr_review.py mine-findings` 결과 2건(PR 1개: #43, 2026-12-03). 닫힐 때 열림 2(PR이 merge 없이 닫힘).
  범주: correctness 1, nit 1. 둘 다 하네스(.agents/bin/workflow: harness-maintenance에서 harness-check 미실행, 오류 메시지의 잘못된 번호).
  문서 본문(docs/**)에 대한 지적은 아직 없다. 문서 기준은 규칙 파일에 근거한다.
- 사용자 직접 댓글 1건(#17: 기획 확정 전 문서라 닫음, 보류 사유는 이슈 트래커에 보존).
- 규칙 파일: AGENTS.md "반복 실수" 표의 "문서가 코드·Swagger와 일치 — 없음(판단 필요) — 리뷰" 행,
  "다른 저장소 변경으로 기존 문서가 틀려지면 그 부분만 수정 — 없음(판단 필요)" 행, "문서 정책", "다른 저장소 변경 뒤 문서 갱신",
  docs/engineering/documentation.md(문서 종류, Wiki Update Check). 이 저장소에는 .agents/rules/가 없다.
- 렌즈: 없음(계획 R7). 지적 근거가 없고 문서 일치 점검은 이 체크리스트로 충분하다.
- 자세한 표: agent-briefs/2026-12-01-jisung-api/plans/review-drafts/findings-mate-docs.md
-->
# mate-docs 리뷰 기준

공통 체크리스트에 더해 이 저장소에서 특히 본다. 이 저장소는 도메인 의미, 시스템 구조, 결정 이유(ADR)처럼 오래 가는 지식만 다룬다.
API 계약은 Backend Swagger, 진행 상황은 Plane이 소유한다(AGENTS.md "다른 저장소 변경 뒤 문서 갱신").

## 1. 문서가 실제와 맞는가 (AGENTS.md: 리뷰 대상)

- 문서가 설명하는 동작·필드·상태·순서가 소유 저장소의 base 브랜치 코드·테스트와 맞는가. API는 Backend `swagger-readonly/app.json`(관리자 API는 `admin.json`)과 맞는가.
  확인한 파일과 줄을 지적의 근거로 적는다. 소유 저장소를 읽을 수 없으면 그 사실을 사람에게 넘긴다.
- 코드에 없는 동작을 쓰지 않는가(AGENTS.md "작업 방식" 3번: 근거 없는 동작을 쓰지 않는다).
- 다른 저장소 변경 때문에 고치는 문서라면, 실제로 달라진 부분만 고쳤는가. API가 바뀌었다는 이유만으로 새 설명을 더하지 않았는가.
  PR 본문에 원래 PR 링크가 있고 제목·branch에 원래 작업의 key가 있는가.

## 2. 문서 종류와 소유

- 문서 종류(domain, runtime, ADR, lesson, research)가 질문에 맞는가(docs/engineering/documentation.md "먼저 문서 종류를 고른다").
  예: 업무 의미는 domain, 실행 순서는 runtime, 선택 이유는 ADR, 결정 전 외부 근거는 research.
- 같은 내용을 여러 문서가 소유하지 않는가. 더 구체적인 소유 문서로 링크하는가.
- 결정이 바뀌었는데 기존 ADR을 현재형으로 고치지 않았는가. 새 ADR로 대체하고 서로 링크하는가.
- research의 결론을 승인된 제품 계약처럼 쓰지 않는가.
- 진행 상태·우선순위·담당자·다음 작업·구현 진행률을 문서에 쓰지 않는가(문서 정책. `scripts/check_docs_policy.py`가 일부를 잡지만 문장 표현은 사람이 본다).

## 3. 찾을 수 있는가

- 새 문서가 `llms.md`와 해당 폴더 `README.md`에 연결됐는가(AGENTS.md "문서 정책").
- 링크가 실제 경로를 가리키는가(이동·이름 변경 뒤 끊긴 링크).

## 4. 쓰면 안 되는 것

- 비밀값, 실제 환경값, access token, private payload를 문서·예시에 쓰지 않는가.

## 5. 하네스(`.agents/**`, `scripts/check_docs_policy.py`)

- 하네스 작업 경로에서도 검사(`harness-check`, 문서 정책 검사)가 실제로 도는가(#43 G1).
- 오류 메시지가 가리키는 문서·번호가 실제와 맞는가(#43 G2).

## 지적하지 않는다

- 문장 다듬기 취향, 문서 범위 밖 개선 제안.
- Wiki Update Check 판정이 `NOT_REQUIRED`인 변경에 "문서도 고치라"는 지적(기본 판정이 `NOT_REQUIRED`다, documentation.md).
- CI가 강제하는 것: `scripts/check_docs_policy.py`(docs-policy CI, `guard commit`), PR 크기·key·증거.

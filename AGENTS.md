# Mate Docs Harness

이 저장소는 Mate의 장기 문서 저장소다. 작업 단위는 다음과 같다.

```text
1 작업(Plane issue MATEP-n 또는 task key) = 1 branch = 1 PR
```

PR은 독립적으로 merge, review, revert 가능한 최소 단위다. 작업은 `origin/main` 기준 새 worktree에서 한다.

규칙은 이 파일에만 쓴다. `CLAUDE.md`는 Claude Code가 이 파일을 읽도록 `@AGENTS.md` 한 줄만 둔다.

## 언어

- 사람이 읽는 글은 한국어로 쓴다: 문서, commit 메시지, PR 제목·본문, 리뷰 답글, Plane 이슈·댓글, 작업 보고.
- 코드 식별자, 명령어, 경로, API 경로, 로그·오류 원문, 외부 고유명사, commit 접두사(`docs:`, `chore:` 등)는 원문 그대로 둔다.
- 영어로 된 플레이북(pstack 등)이나 도구 출력을 따를 때도 산출물은 한국어로 쓴다.

## 문서 정책

- 무엇을 어떤 문서 종류로 쓸지, 쓰지 않을지는 `docs/engineering/documentation.md`를 따른다.
- 진행 상태, 우선순위, 담당자, 다음 작업은 문서에 쓰지 않는다. 그 정보는 Plane이 소유한다.
- 독자가 질문으로 문서를 찾도록 새 문서는 `llms.md`와 해당 폴더 `README.md`에 연결한다.
- 문서 정책 검사는 `python3 scripts/check_docs_policy.py`다. CI(`.github/workflows/docs-policy.yml`)와 `guard commit`이 같은 검사를 돌린다.

## 다른 저장소 변경 뒤 문서 갱신

- 기록 위치를 나눈다. API 계약(요청·응답·오류)은 Backend Swagger, 이슈와 진행 상황은 Plane, 이 저장소는 도메인 의미·시스템 구조·결정 이유처럼 오래 가는 지식이다.
- API가 바뀌었다는 이유만으로 이 저장소를 고치지 않는다. 다른 저장소의 변경으로 기존 문서나 ADR의 설명이 실제 동작과 달라질 때만 그 부분을 고친다(`docs/engineering/documentation.md`의 Wiki Update Check).
- 고칠 때는 문서 PR 제목과 branch에 원래 작업의 Plane key를 넣고, 본문에 원래 PR 링크를 둔다.

## PR 크기

사용자가 PR을 직접 읽을 수 있도록 PR 하나의 추가 줄을 약 400줄로 제한한다(`pr_type`: `docs`, `harness`).

- 삭제 줄, 통째로 삭제한 파일, 외부 원본 `.agents/pstack/`은 세지 않는다.
- 넘으면 각각 단독 merge 가능한 PR로 나눈다. 앞 PR이 merge된 뒤 다음 PR을 `origin/main`에서 시작한다.
- 나눌 수 없으면 plan에 `size_exception: <이유>`를 적고 PR 본문 첫 줄에 같은 이유를 밝힌다.
- `.agents/bin/workflow guard commit`이 이 상한을 검사한다.

## 작업 방식: pstack

작업은 pstack(`.agents/pstack/`, Claude Code용으로 수정한 원본 일부)을 따른다.

1. `.agents/pstack/skills/poteto-mode/SKILL.md`를 먼저 읽는다.
2. 작업에 맞는 플레이북을 고르고 기록한다.

```bash
.agents/bin/workflow docs                 # 문서 쓰기·고치기
.agents/bin/workflow investigation        # 읽기 전용 조사
.agents/bin/workflow multi-phase-plan     # 여러 PR로 나눌 큰 문서 작업의 계획
.agents/bin/workflow harness-maintenance  # AGENTS.md, CLAUDE.md, .agents/**, PR 틀만
```

3. `docs` 플레이북은 다음 순서다.
   - `docs/engineering/documentation.md`로 문서 종류와 소유 문서를 고른다. `llms.md`에서 관련 기존 문서 1~2개만 읽는다.
   - 쓰기 전에 소유 저장소의 코드·테스트(API는 테스트 Swagger)를 직접 확인한다. 근거 없는 동작을 쓰지 않는다.
   - pstack `technical-writing`과 `unslop` 스킬로 글을 다듬는다.
   - 새 문서를 `llms.md`와 폴더 `README.md`에 연결한다.
4. 커밋할 작업은 `.agents/local/plan.md`(git 추적 안 함)에 key와 `pr_type`을 둔다.

```text
plane_issue: MATEP-n            # 또는 task_key: TASK-YYYYMMDD-slug
pr_type: docs                   # docs | harness (생략하면 플레이북 기준)
size_exception:                 # 상한을 넘길 때만 이유
```

5. 마지막은 pstack의 Opening a PR이다. commit 직전 `.agents/bin/workflow evidence`로 증거를 만들고 `.agents/bin/workflow guard commit`을 통과한다. PR 본문은 `.github/pull_request_template.md` 틀(왜 바꿨나요 / 무엇이 바뀌나요 / 바뀌지 않는 것 / 확인한 방법 / 화면 증거 / 조심할 점)로, 짧은 문장과 항목으로 나눠 읽기 쉽게 채운다.

pstack과 이 문서가 충돌하면 이 문서를 따른다.

## 화면 증거

- 문서 저장소에는 화면이 없으므로 `mode: unavailable`이 기본이자 유일한 형식이다.
- `.agents/bin/workflow evidence`가 문서 정책 검사를 돌리고 그 로그를 대체 검증으로 담은 manifest를 `.agents/local/pr-evidence/<key>.json`에 쓴다. `guard commit`이 이 manifest가 현재 diff와 맞는지 검사한다.
- PR 본문 `## 화면 증거`에는 "화면 없음"과 대신 확인한 것을 쓴다.

## 승인

- 사용자는 착수 범위(Plane 이슈·작업 지시서)와 merge를 결정한다. Plane 이슈를 새로 쓰거나 고칠 때는 `.agents/docs/user-explanation.md`의 이슈 틀을 쓴다.
- 승인된 범위 안의 문서 작성, 리뷰 반영, commit·push·PR은 단계별 승인 없이 진행한다.
- 범위가 바뀌거나 정책·기획 결정이 필요하면 그 결정만 모아 사용자에게 묻는다.
- merge, 비밀정보·권한·보안 설정, 저장소 보호 규칙·CI 변경은 사용자 승인 없이 하지 않는다.

## 프로젝트 규칙

- 다른 Mate 저장소는 문서 근거 확인에 필요한 파일만 읽는다. 그 저장소에서 build·test·dependency 설치·format은 하지 않는다. `mate-frontend`는 수정하지 않는다.
- 현재 작업 밖의 사용자 변경을 되돌리거나 삭제하거나 일괄 포맷하지 않는다.
- 비밀값, 실제 환경값, access token, private payload를 문서에 쓰지 않는다.
- branch와 PR 제목에는 Plane key(`MATEP-n`) 또는 task key를 넣는다. PR 본문에는 Plane 이슈 링크를 넣는다.
- 사용자에게 하는 설명은 결과와 전후 변화를 먼저, 근거를 그다음에 쓴다(`.agents/docs/user-explanation.md`).
- 하네스 전용 작업(`harness-maintenance`)은 `AGENTS.md`, `CLAUDE.md`, `.gitattributes`, `.agents/**`, `.github/pull_request_template.md`만 바꾸며 문서 경로가 섞이면 중단한다.
- PR 리뷰 봇: mate-pjt/agent-tools. 이 저장소의 리뷰 기준·위험도·렌즈는 .agents/review/에 있고, 바꾸면 사람이 merge한다.

## 반복 실수는 검사로 막는다

- 같은 지적(사용자·리뷰)이 두 번 나오면 `.agents/pstack/skills/correct/SKILL.md`대로 가장 높은 단계에서 막는다: 구조 → 검사 스크립트(오류 메시지에 고치는 방법) → 문서.
- 아래 표에 규칙과 강제 수단을 함께 둔다. 강제 수단이 없는 규칙이 다시 어겨지면 같은 변경에서 검사로 올린다.

| 규칙 | 강제 수단 |
| --- | --- |
| 진행 상태·작업 관리 구조 금지 | `scripts/check_docs_policy.py` (CI, `guard commit`) |
| PR 크기 상한, branch·key 일치, 증거 manifest | `.agents/bin/workflow guard commit` |
| 하네스 스크립트 문법 | `.agents/bin/harness-check` |
| 다른 저장소 변경으로 기존 문서가 틀려지면 그 부분만 수정 | 없음(판단 필요) — 작업 보고에서 확인 |
| 문서가 코드·Swagger와 일치 | 없음(판단 필요) — 리뷰 |

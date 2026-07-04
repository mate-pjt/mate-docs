# Issue Context Pack

Issue Context Pack은 agent가 작업을 시작할 때 Linear, LLM Wiki, task 파일, git diff를 반복해서 펼치는 비용이 클 때만 만드는 선택적 작업 지도다.

## 목적

한 issue를 진행할 때 필요한 최소 맥락만 20~40줄 안에 모은다.

Context Pack은 필수 문서가 아니다. 구현 명세는 `implementation_plan.md`에 있고, 작업 상태는 Linear에 있다. Context Pack은 current-focus, plan metadata, Handoff Summary, diff stat만으로는 반복 비용이 큰 경우에만 쓰는 라우터다.

## 위치

repo별로 관리한다.

```text
mate-backend/tasks/context/MAT-23.md
mate-pipelines/tasks/context/MAT-17.md
```

cross-repo parent issue는 각 repo의 child issue Context Pack만 둔다. parent issue의 긴 배경을 복사하지 않는다.

## 언제 만든다

- 기본값은 만들지 않는다.
- cross-repo 작업이 길고 복잡할 때 만든다.
- Linear 접근이 불안정하거나 일부 agent가 Linear를 볼 수 없을 때 만든다.
- 며칠 이상 끊겨서 이어받을 가능성이 높을 때 만든다.
- 같은 issue에서 여러 agent가 같은 맥락을 반복 조회하고 있을 때 만든다.
- phase가 바뀌어도 매번 갱신하지 않는다. 핵심 파일, 위험, 검증 명령이 바뀔 때만 갱신한다.

## 읽는 순서

agent는 작업 시작 시 기본적으로 다음 순서를 따른다.

1. 사용자 요청
2. 현재 branch의 Linear key
3. Linear current-focus 또는 issue status/labels
4. `implementation_plan.md` metadata
5. 현재 workflow의 `tasks/*.md` Handoff Summary
6. `git diff --stat`, `git diff --name-only`
7. 필요한 문서의 필요한 섹션
8. 필요한 파일의 targeted diff

Context Pack이 이미 있거나 위 정보만으로 부족한 예외 상황이면 3~5 사이에서 `tasks/context/MAT-xx.md`를 읽는다.

Context Pack이 충분하면 Linear issue description, parent issue, LLM Wiki 전체 문서를 다시 읽지 않는다.

## 템플릿

```md
# MAT-xx Context Pack

- Issue:
- Repo:
- Branch:
- Active track:
- Parent:
- Phase:
- Goal:
- Non-goals:
- Key docs:
- Source of truth:
- Changed files:
- Must not touch:
- External contract:
- Validation:
- Known risks:
- Next reader:
```

## 작성 규칙

- 20~40줄을 넘기지 않는다.
- 긴 배경 설명을 복사하지 않는다.
- Linear issue description, implementation plan, wiki 문서 링크만 남긴다.
- `Changed files`는 실제 작업 후 갱신해도 되지만, 전체 diff를 붙이지 않는다.
- 완료 기록은 남기지 않는다. 완료 이력은 Git, PR, Linear에 맡긴다.

## 금지

- `implementation_plan.md` 내용을 그대로 복사
- task detail 전체 복사
- 테스트 실패 로그 복사
- Linear comment 전체 복사
- LLM Wiki 문서 요약본을 장황하게 재작성

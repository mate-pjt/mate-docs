#!/usr/bin/env python3
"""Reject project-progress tracking structures from the long-term docs repository."""

from __future__ import annotations

import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_PATHS = (ROOT / "docs" / "reports", ROOT / "workboard")
FORBIDDEN_FILE_TOKENS = ("progress", "workboard", "backlog")
FORBIDDEN_HEADING = re.compile(
    r"^#{1,6}\s+(?:"
    r"현재 구현 (?:상태|순서|경계)|"
    r"완료한 작업|다음에 해야 할 것|후속 구현 작업|"
    r"학습 현황|진도 대시보드|학습 기록|현재 남은 질문|다음 학습 세션|"
    r"우선순위와 상태|추천 발행 흐름"
    r")\s*$"
)
FORBIDDEN_CAREER_CONTENT = re.compile(
    r"면접|취업|이력서|포트폴리오|채용|블로그|\b(?:interview|resume|career|blog)\b",
    re.IGNORECASE,
)


def main() -> int:
    findings: list[str] = []

    for path in FORBIDDEN_PATHS:
        if path.exists() and any(candidate.is_file() for candidate in path.rglob("*")):
            findings.append(f"forbidden progress-tracking path: {path.relative_to(ROOT)}")

    docs_files = sorted((ROOT / "docs").rglob("*.md"))
    policy_files = [ROOT / "README.md", ROOT / "llms.md", *docs_files]
    policy_files.extend(sorted((ROOT / "templates").glob("*.md")))

    for path in docs_files:
        lowered_name = path.name.lower()
        if any(token in lowered_name for token in FORBIDDEN_FILE_TOKENS):
            findings.append(f"progress-tracking filename: {path.relative_to(ROOT)}")

    for path in policy_files:
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if FORBIDDEN_HEADING.match(line):
                findings.append(
                    f"progress-tracking heading: {path.relative_to(ROOT)}:{line_number}: {line}"
                )
            if FORBIDDEN_CAREER_CONTENT.search(line):
                findings.append(
                    f"career-preparation content: {path.relative_to(ROOT)}:{line_number}"
                )

    if findings:
        print("Long-term docs policy violations found:")
        for finding in findings:
            print(f"- {finding}")
        return 1

    print("Long-term docs policy check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

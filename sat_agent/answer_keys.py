from __future__ import annotations

import re
from pathlib import Path


TEST_NUMBER_RE = re.compile(r"(?:scoring-)?sat-practice-test-(\d+)", re.I)
SCORING_FILE_RE = re.compile(r"^scoring-sat-practice-test-\d+", re.I)
SUPPORT_FILE_RE = re.compile(r"^(?:scoring-|.*answer-explanations|.*essay)", re.I)
ANSWER_LINE_RE = re.compile(r"(?m)^\s*\d{1,3}\s+([A-D])\s*$")


def official_test_number(path: Path) -> str | None:
    match = TEST_NUMBER_RE.search(path.name)
    return match.group(1) if match else None


def is_official_scoring_file(path: Path) -> bool:
    return bool(SCORING_FILE_RE.search(path.name))


def is_support_file(path: Path) -> bool:
    return bool(SUPPORT_FILE_RE.search(path.name))


def extract_official_answer_sequence(text: str) -> list[str]:
    return [match.group(1).upper() for match in ANSWER_LINE_RE.finditer(text)]

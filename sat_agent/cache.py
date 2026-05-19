from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from sat_agent.models import Question


CACHE_VERSION = 16


class QuestionCache:
    def __init__(self, papers_dir: Path) -> None:
        self.path = papers_dir / ".sat_agent_cache.json"
        self.data = self._load()
        self.dirty = False

    def get_questions(self, path: Path) -> list[Question] | None:
        entry = self._valid_entry(path)
        if not entry:
            return None
        return [Question(**item) for item in entry.get("questions", [])]

    def set_questions(self, path: Path, questions: list[Question]) -> None:
        self.data["files"][str(path)] = {
            **_fingerprint(path),
            "questions": [asdict(question) for question in questions],
        }
        self.dirty = True

    def get_answers(self, path: Path) -> list[str] | None:
        entry = self._valid_entry(path)
        if not entry:
            return None
        answers = entry.get("answers")
        return list(answers) if isinstance(answers, list) else None

    def set_answers(self, path: Path, answers: list[str]) -> None:
        self.data["files"][str(path)] = {
            **_fingerprint(path),
            "answers": answers,
        }
        self.dirty = True

    def save(self) -> None:
        if not self.dirty:
            return
        self.path.write_text(json.dumps(self.data), encoding="utf-8")
        self.dirty = False

    def _valid_entry(self, path: Path) -> dict[str, Any] | None:
        entry = self.data.get("files", {}).get(str(path))
        if not isinstance(entry, dict):
            return None
        fingerprint = _fingerprint(path)
        if entry.get("size") != fingerprint["size"]:
            return None
        if entry.get("mtime_ns") != fingerprint["mtime_ns"]:
            return None
        return entry

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"version": CACHE_VERSION, "files": {}}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {"version": CACHE_VERSION, "files": {}}
        if data.get("version") != CACHE_VERSION:
            return {"version": CACHE_VERSION, "files": {}}
        if not isinstance(data.get("files"), dict):
            return {"version": CACHE_VERSION, "files": {}}
        return data


def _fingerprint(path: Path) -> dict[str, int]:
    stat = path.stat()
    return {"size": stat.st_size, "mtime_ns": stat.st_mtime_ns}

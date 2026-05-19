from __future__ import annotations

import json
import mimetypes
import uuid
from dataclasses import dataclass
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from sat_agent.agent import SATPracticeAgent
from sat_agent.models import Question, QuizReport
from sat_agent.reader import SUPPORTED_EXTENSIONS
from sat_agent.web_fetch import fetch_official_sat_papers


@dataclass(frozen=True)
class QuizSegment:
    topic: str
    start: int
    end: int


class QuizSession:
    def __init__(self, questions: list[Question], segments: list[QuizSegment]) -> None:
        self.questions = questions
        self.segments = segments
        self.segment_index = 0
        self.index = 0
        self.report = QuizReport()
        self.checkpoint_pending = False

    @property
    def current(self) -> Question | None:
        if self.checkpoint_pending or self.index >= len(self.questions):
            return None
        return self.questions[self.index]

    @property
    def current_segment(self) -> QuizSegment | None:
        if self.segment_index >= len(self.segments):
            return None
        return self.segments[self.segment_index]

    @property
    def done(self) -> bool:
        return self.index >= len(self.questions) and not self.checkpoint_pending

    def continue_after_checkpoint(self) -> None:
        if not self.checkpoint_pending:
            return
        self.checkpoint_pending = False
        self.segment_index += 1


class SATWebApp:
    def __init__(self, papers_dir: Path, static_dir: Path, seed: int | None = None) -> None:
        self.papers_dir = papers_dir
        self.static_dir = static_dir
        self.agent = SATPracticeAgent(papers_dir, seed=seed)
        self.sessions: dict[str, QuizSession] = {}
        self.reload()

    def reload(self) -> None:
        self.agent.ingest()

    def summary(self) -> dict[str, object]:
        questions = self.agent.questions
        papers = []
        for source in sorted({question.source for question in questions}):
            paper_questions = [question for question in questions if question.source == source]
            papers.append(
                {
                    "source": source,
                    "questions": len(paper_questions),
                    "graded": sum(1 for question in paper_questions if question.answer),
                }
            )

        topics = []
        for topic in self.agent.topics():
            topic_questions = [question for question in questions if question.topic == topic]
            topics.append({"topic": topic, "questions": len(topic_questions)})

        return {
            "questionCount": len(questions),
            "paperCount": len(papers),
            "papers": papers,
            "topics": topics,
        }

    def start_session(self, payload: dict[str, object]) -> dict[str, object]:
        topic = payload.get("topic")
        topic_value = str(topic) if topic else None
        block_size = int(payload.get("count") or 20)
        use_all = bool(payload.get("all"))
        questions, segments = self._build_topic_segments(
            topic=topic_value,
            block_size=max(1, block_size),
            use_all=use_all,
        )
        if not questions:
            raise ValueError("No questions found for that selection.")

        session_id = str(uuid.uuid4())
        session = QuizSession(questions, segments)
        self.sessions[session_id] = session
        return self._session_payload(session_id, session)

    def answer(self, payload: dict[str, object]) -> dict[str, object]:
        session_id = str(payload.get("sessionId") or "")
        answer = str(payload.get("answer") or "")
        session = self.sessions.get(session_id)
        if session is None:
            raise ValueError("Quiz session was not found.")

        question = session.current
        if question is None:
            return self._session_payload(session_id, session)

        result = self.agent.grade_answer(question, answer)
        session.report.results.append(result)
        session.index += 1
        segment = session.current_segment
        if segment and session.index >= segment.end:
            session.checkpoint_pending = True
        response = self._session_payload(session_id, session)
        response["lastResult"] = {
            "correct": result.correct,
            "correctAnswer": question.answer,
            "userAnswer": result.user_answer,
        }
        return response

    def continue_session(self, payload: dict[str, object]) -> dict[str, object]:
        session_id = str(payload.get("sessionId") or "")
        session = self.sessions.get(session_id)
        if session is None:
            raise ValueError("Quiz session was not found.")
        session.continue_after_checkpoint()
        return self._session_payload(session_id, session)

    def upload_papers(self, files: list[tuple[str, bytes]]) -> dict[str, object]:
        upload_dir = self.papers_dir / "uploads"
        upload_dir.mkdir(parents=True, exist_ok=True)
        saved: list[str] = []

        for filename, content in files:
            safe_name = _safe_filename(filename)
            suffix = Path(safe_name).suffix.lower()
            if suffix not in SUPPORTED_EXTENSIONS:
                raise ValueError(f"Unsupported file type for {safe_name}. Use PDF, TXT, or MD.")
            target = _unique_path(upload_dir / safe_name)
            target.write_bytes(content)
            saved.append(str(target.relative_to(self.papers_dir)))

        self.reload()
        summary = self.summary()
        summary["uploaded"] = saved
        return summary

    def fetch_official_papers(self, payload: dict[str, object]) -> dict[str, object]:
        limit_value = payload.get("limit")
        max_files = int(limit_value) if limit_value else None
        fetch_summary = fetch_official_sat_papers(
            self.papers_dir / "official-college-board",
            max_files=max_files,
        )
        self.reload()
        summary = self.summary()
        summary["fetch"] = {
            "sourceUrl": fetch_summary.source_url,
            "discovered": fetch_summary.discovered,
            "downloaded": [str(Path(path).relative_to(self.papers_dir)) for path in fetch_summary.downloaded],
            "skipped": [str(Path(path).relative_to(self.papers_dir)) for path in fetch_summary.skipped],
        }
        return summary

    def _session_payload(self, session_id: str, session: QuizSession) -> dict[str, object]:
        question = session.current
        done = session.done
        checkpoint = self._checkpoint_payload(session) if session.checkpoint_pending else None
        segment = session.current_segment
        return {
            "sessionId": session_id,
            "done": done,
            "index": min(session.index + 1, len(session.questions)),
            "answered": session.index,
            "total": len(session.questions),
            "blockSize": segment.end - segment.start if segment else 0,
            "blockAnswered": session.index - segment.start if segment else 0,
            "blockTopic": segment.topic if segment else None,
            "question": None if question is None else _question_payload(question),
            "checkpoint": checkpoint,
            "scores": _score_payload(session.report) if done else [],
        }

    def _checkpoint_payload(self, session: QuizSession) -> dict[str, object] | None:
        segment = session.current_segment
        if not segment:
            return None
        report = QuizReport(session.report.results[segment.start : segment.end])
        return {
            "topic": segment.topic,
            "answered": segment.end - segment.start,
            "hasNext": segment.end < len(session.questions),
            "scores": _score_payload(report),
        }

    def _build_topic_segments(
        self,
        topic: str | None,
        block_size: int,
        use_all: bool,
    ) -> tuple[list[Question], list[QuizSegment]]:
        grouped: dict[str, list[Question]] = {}
        for question in self.agent.questions:
            if topic and question.topic.lower() != topic.lower():
                continue
            grouped.setdefault(question.topic, []).append(question)

        topics = sorted(grouped)
        self.agent.random.shuffle(topics)

        questions: list[Question] = []
        segments: list[QuizSegment] = []
        for topic_name in topics:
            topic_questions = grouped[topic_name][:]
            self.agent.random.shuffle(topic_questions)
            chunks = _chunks(topic_questions, block_size) if use_all else [topic_questions[:block_size]]
            for chunk in chunks:
                if not chunk:
                    continue
                start = len(questions)
                questions.extend(chunk)
                segments.append(QuizSegment(topic=topic_name, start=start, end=len(questions)))

        return questions, segments


def create_handler(app: SATWebApp) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_HEAD(self) -> None:
            parsed = urlparse(self.path)
            self._serve_static(parsed.path, head_only=True)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/summary":
                self._send_json(app.summary())
                return
            if parsed.path == "/api/reload":
                app.reload()
                self._send_json(app.summary())
                return
            self._serve_static(parsed.path)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            try:
                if parsed.path == "/api/upload":
                    self._send_json(app.upload_papers(self._read_multipart_files()))
                    return

                payload = self._read_json()
                if parsed.path == "/api/fetch-official":
                    self._send_json(app.fetch_official_papers(payload))
                    return
                if parsed.path == "/api/start":
                    self._send_json(app.start_session(payload))
                    return
                if parsed.path == "/api/answer":
                    self._send_json(app.answer(payload))
                    return
                if parsed.path == "/api/continue":
                    self._send_json(app.continue_session(payload))
                    return
                self._send_json({"error": "Not found"}, status=404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)

        def log_message(self, format: str, *args: object) -> None:
            return

        def _read_json(self) -> dict[str, object]:
            length = int(self.headers.get("Content-Length", "0"))
            if length == 0:
                return {}
            raw = self.rfile.read(length).decode("utf-8")
            return json.loads(raw)

        def _read_multipart_files(self) -> list[tuple[str, bytes]]:
            content_type = self.headers.get("Content-Type", "")
            if "multipart/form-data" not in content_type:
                raise ValueError("Upload must use multipart/form-data.")

            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            header = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8")
            message = BytesParser(policy=default).parsebytes(header + body)
            files: list[tuple[str, bytes]] = []

            for part in message.iter_parts():
                filename = part.get_filename()
                if filename:
                    payload = part.get_payload(decode=True) or b""
                    files.append((filename, payload))

            if not files:
                raise ValueError("No files were uploaded.")
            return files

        def _serve_static(self, request_path: str, head_only: bool = False) -> None:
            relative = "index.html" if request_path == "/" else unquote(request_path.lstrip("/"))
            path = (app.static_dir / relative).resolve()
            static_root = app.static_dir.resolve()
            if static_root not in path.parents and path != static_root:
                self._send_json({"error": "Invalid path"}, status=403)
                return
            if not path.exists() or not path.is_file():
                self._send_json({"error": "Not found"}, status=404)
                return

            content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            body = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if not head_only:
                self.wfile.write(body)

        def _send_json(self, payload: dict[str, object], status: int = 200) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

    return Handler


def run_server(host: str, port: int, papers_dir: Path, static_dir: Path) -> None:
    app = SATWebApp(papers_dir=papers_dir, static_dir=static_dir)
    server = ThreadingHTTPServer((host, port), create_handler(app))
    print(f"SAT Practice Agent UI running at http://{host}:{port}")
    server.serve_forever()


def _question_payload(question: Question) -> dict[str, object]:
    return {
        "id": question.id,
        "prompt": question.prompt,
        "choices": question.choices,
        "topic": question.topic,
        "source": question.source,
        "page": question.page,
        "image": question.image,
    }


def _score_payload(report: QuizReport) -> list[dict[str, object]]:
    return [
        {
            "topic": score.topic,
            "correct": score.correct,
            "total": score.total,
            "ungraded": score.ungraded,
            "percent": score.percent,
            "grade": score.grade,
        }
        for score in report.topic_scores()
    ]


def _chunks(items: list[Question], size: int) -> list[list[Question]]:
    return [items[index : index + size] for index in range(0, len(items), size)]


def _safe_filename(filename: str) -> str:
    name = Path(filename).name.strip().replace(" ", "_")
    cleaned = "".join(char for char in name if char.isalnum() or char in {"-", "_", "."})
    if not cleaned or cleaned in {".", ".."}:
        raise ValueError("Uploaded file has an invalid filename.")
    return cleaned


def _unique_path(path: Path) -> Path:
    if not path.exists():
        return path

    stem = path.stem
    suffix = path.suffix
    for index in range(2, 1000):
        candidate = path.with_name(f"{stem}-{index}{suffix}")
        if not candidate.exists():
            return candidate
    raise ValueError(f"Could not create a unique filename for {path.name}.")

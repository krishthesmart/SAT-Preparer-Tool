from pathlib import Path

from sat_agent.web_app import SATWebApp
from sat_agent.web_fetch import FetchSummary


def write_paper(path: Path) -> None:
    path.write_text(
        """
Question 1. Which linear equation has slope 1?
A. y = x
B. y = 2x
C. y = 3x
D. y = 4x
Answer: 1 A

Question 2. Which transition shows contrast?
A. Also
B. However
C. Therefore
D. Next
Answer: 2 B
""",
        encoding="utf-8",
    )


def test_web_app_summary_and_quiz_session(tmp_path: Path) -> None:
    papers = tmp_path / "papers"
    papers.mkdir()
    write_paper(papers / "paper.txt")

    static = tmp_path / "static"
    static.mkdir()
    app = SATWebApp(papers_dir=papers, static_dir=static, seed=1)

    summary = app.summary()
    assert summary["paperCount"] == 1
    assert summary["questionCount"] == 2

    session = app.start_session({"all": True})
    assert session["total"] == 2
    assert session["question"] is not None

    first_answer = session["question"]["choices"]
    assert first_answer

    response = app.answer({"sessionId": session["sessionId"], "answer": "A"})
    assert response["answered"] == 1
    assert "lastResult" in response


def test_web_app_shows_topic_checkpoint_after_block(tmp_path: Path) -> None:
    papers = tmp_path / "papers"
    papers.mkdir()
    write_paper(papers / "paper.txt")

    static = tmp_path / "static"
    static.mkdir()
    app = SATWebApp(papers_dir=papers, static_dir=static, seed=1)

    session = app.start_session({"count": 1})
    assert session["blockSize"] == 1
    assert session["blockTopic"]

    response = app.answer({"sessionId": session["sessionId"], "answer": "A"})

    assert response["checkpoint"] is not None
    assert response["question"] is None
    assert response["checkpoint"]["answered"] == 1
    assert response["checkpoint"]["scores"]

    continued = app.continue_session({"sessionId": session["sessionId"]})
    assert continued["checkpoint"] is None
    assert continued["done"] or continued["question"] is not None


def test_web_app_uploads_papers(tmp_path: Path) -> None:
    papers = tmp_path / "papers"
    papers.mkdir()
    static = tmp_path / "static"
    static.mkdir()
    app = SATWebApp(papers_dir=papers, static_dir=static, seed=1)

    summary = app.upload_papers(
        [
            (
                "new paper.txt",
                b"""
Question 1. Which linear equation has slope 1?
A. y = x
B. y = 2x
C. y = 3x
D. y = 4x
Answer: 1 A
""",
            )
        ]
    )

    assert summary["uploaded"] == ["uploads/new_paper.txt"]
    assert summary["paperCount"] == 1
    assert summary["questionCount"] == 1
    assert (papers / "uploads" / "new_paper.txt").exists()


def test_web_app_fetches_official_papers(monkeypatch, tmp_path: Path) -> None:
    papers = tmp_path / "papers"
    papers.mkdir()
    static = tmp_path / "static"
    static.mkdir()

    def fake_fetch(destination: Path, max_files: int | None = None) -> FetchSummary:
        destination.mkdir(parents=True)
        target = destination / "sat-practice-test-4-digital.txt"
        target.write_text(
            """
Question 1. Which linear equation has slope 1?
A. y = x
B. y = 2x
C. y = 3x
D. y = 4x
Answer: 1 A
""",
            encoding="utf-8",
        )
        return FetchSummary(
            source_url="https://satsuite.collegeboard.org/practice/practice-tests/paper",
            discovered=1,
            downloaded=[str(target)],
            skipped=[],
        )

    monkeypatch.setattr("sat_agent.web_app.fetch_official_sat_papers", fake_fetch)
    app = SATWebApp(papers_dir=papers, static_dir=static, seed=1)

    summary = app.fetch_official_papers({})

    assert summary["paperCount"] == 1
    assert summary["questionCount"] == 1
    assert summary["fetch"]["downloaded"] == [
        "official-college-board/sat-practice-test-4-digital.txt"
    ]

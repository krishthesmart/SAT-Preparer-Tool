from pathlib import Path

from sat_agent.agent import SATPracticeAgent


def test_agent_loads_all_nested_papers_and_preserves_sources(tmp_path: Path) -> None:
    root_paper = tmp_path / "test_1.txt"
    root_paper.write_text(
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
    nested_dir = tmp_path / "2024"
    nested_dir.mkdir()
    nested_paper = nested_dir / "test_2.txt"
    nested_paper.write_text(
        """
Question 1. Which transition shows contrast?
A. Also
B. However
C. Therefore
D. Next
Answer: 1 B
""",
        encoding="utf-8",
    )

    agent = SATPracticeAgent(tmp_path, seed=1)
    questions = agent.ingest()

    assert len(questions) == 2
    assert {question.source for question in questions} == {"test_1.txt", "2024/test_2.txt"}
    assert len(agent.select_questions(count=None)) == 2


def test_agent_applies_official_scoring_guide_answers(tmp_path: Path) -> None:
    test_pdf_text = """
1
Which linear equation has slope 1?
A) y = x
B) y = 2x
C) y = 3x
D) y = 4x
2
Which transition shows contrast?
A) Also
B) However
C) Therefore
D) Next
"""
    scoring_text = """
SAT Practice Test Worksheet:
Answer Key
QUESTION #CORRECT
1 A
2 B
"""
    (tmp_path / "sat-practice-test-4-digital.txt").write_text(test_pdf_text, encoding="utf-8")
    (tmp_path / "scoring-sat-practice-test-4-digital.txt").write_text(
        scoring_text,
        encoding="utf-8",
    )

    agent = SATPracticeAgent(tmp_path, seed=1)
    questions = agent.ingest()

    assert [question.answer for question in questions] == ["A", "B"]
    assert all("scoring" not in question.source for question in questions)

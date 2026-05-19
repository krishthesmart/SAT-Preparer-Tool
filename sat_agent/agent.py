from __future__ import annotations

import random
from dataclasses import replace
from pathlib import Path

from sat_agent.answer_keys import (
    extract_official_answer_sequence,
    is_official_scoring_file,
    is_support_file,
    official_test_number,
)
from sat_agent.cache import QuestionCache
from sat_agent.models import Question, QuestionResult, QuizReport
from sat_agent.parser import parse_questions
from sat_agent.pdf_assets import extract_pdf_page_images, read_pdf_with_page_markers
from sat_agent.reader import iter_paper_paths, read_paper


class SATPracticeAgent:
    def __init__(self, papers_dir: Path, seed: int | None = None) -> None:
        self.papers_dir = papers_dir
        self.assets_dir = Path("web_static/generated/pdf-pages")
        self.random = random.Random(seed)
        self.questions: list[Question] = []

    def ingest(self) -> list[Question]:
        cache = QuestionCache(self.papers_dir)
        paths = list(iter_paper_paths(self.papers_dir))
        official_answers = _official_answer_keys(paths, cache)
        questions: list[Question] = []
        for source in paths:
            if is_support_file(source):
                continue
            display_source = source.relative_to(self.papers_dir)
            parsed = cache.get_questions(source)
            if parsed is None:
                if source.suffix.lower() == ".pdf":
                    text, page_markers = read_pdf_with_page_markers(source)
                    page_images = extract_pdf_page_images(
                        source,
                        output_root=self.assets_dir,
                        url_prefix="/generated/pdf-pages",
                    )
                    parsed = parse_questions(display_source, text, page_markers, page_images)
                else:
                    parsed = parse_questions(display_source, read_paper(source))
                cache.set_questions(source, parsed)
            test_number = official_test_number(source)
            if test_number and test_number in official_answers:
                parsed = _apply_answer_sequence(parsed, official_answers[test_number])
            questions.extend(parsed)
        cache.save()
        self.questions = questions
        return self.questions

    def topics(self) -> list[str]:
        return sorted({question.topic for question in self.questions})

    def select_questions(self, count: int | None = 10, topic: str | None = None) -> list[Question]:
        pool = self.questions
        if topic:
            normalized = topic.lower()
            pool = [question for question in pool if question.topic.lower() == normalized]

        selected = pool[:]
        self.random.shuffle(selected)
        if count is None:
            return selected
        return selected[:count]

    def grade_answer(self, question: Question, user_answer: str) -> QuestionResult:
        answer = user_answer.strip().upper()
        if question.answer is None:
            return QuestionResult(question=question, user_answer=answer, correct=None)
        return QuestionResult(
            question=question,
            user_answer=answer,
            correct=answer == question.answer.upper(),
        )

    def run_interactive_quiz(self, count: int | None = 10, topic: str | None = None) -> QuizReport:
        if not self.questions:
            self.ingest()

        selected = self.select_questions(count=count, topic=topic)
        if not selected:
            raise ValueError("No questions found for the requested quiz.")

        report = QuizReport()
        for index, question in enumerate(selected, start=1):
            print(f"\nQuestion {index} [{question.topic}] from {question.source}")
            print(question.prompt)
            for label in sorted(question.choices):
                print(f"  {label}. {question.choices[label]}")

            answer = _read_choice()
            result = self.grade_answer(question, answer)
            report.results.append(result)

            if result.correct is None:
                print("Saved. This question has no answer key, so it is ungraded.")
            elif result.correct:
                print("Correct.")
            else:
                print(f"Incorrect. Correct answer: {question.answer}")

        return report


def _read_choice() -> str:
    while True:
        value = input("Your answer (A-D): ").strip().upper()
        if value in {"A", "B", "C", "D"}:
            return value
        print("Enter A, B, C, or D.")


def _official_answer_keys(paths: list[Path], cache: QuestionCache) -> dict[str, list[str]]:
    keys: dict[str, list[str]] = {}
    for source in paths:
        if not is_official_scoring_file(source):
            continue
        test_number = official_test_number(source)
        if not test_number:
            continue
        answers = cache.get_answers(source)
        if answers is None:
            answers = extract_official_answer_sequence(read_paper(source))
            cache.set_answers(source, answers)
        keys[test_number] = answers
    return keys


def _apply_answer_sequence(questions: list[Question], answers: list[str]) -> list[Question]:
    keyed: list[Question] = []
    for index, question in enumerate(questions):
        if question.answer or index >= len(answers):
            keyed.append(question)
        else:
            keyed.append(replace(question, answer=answers[index]))
    return keyed

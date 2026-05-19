from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Question:
    id: str
    prompt: str
    choices: dict[str, str]
    answer: str | None
    topic: str
    source: str
    page: int | None = None
    image: str | None = None


@dataclass
class QuestionResult:
    question: Question
    user_answer: str
    correct: bool | None


@dataclass
class TopicScore:
    topic: str
    correct: int = 0
    total: int = 0
    ungraded: int = 0

    @property
    def percent(self) -> float | None:
        if self.total == 0:
            return None
        return round((self.correct / self.total) * 100, 1)

    @property
    def grade(self) -> str:
        if self.total == 0:
            return "Ungraded"
        percent = self.percent or 0
        if percent >= 90:
            return "Excellent"
        if percent >= 75:
            return "Strong"
        if percent >= 60:
            return "Developing"
        return "Needs practice"


@dataclass
class QuizReport:
    results: list[QuestionResult] = field(default_factory=list)

    def topic_scores(self) -> list[TopicScore]:
        scores: dict[str, TopicScore] = {}
        for result in self.results:
            topic = result.question.topic
            score = scores.setdefault(topic, TopicScore(topic=topic))
            if result.correct is None:
                score.ungraded += 1
                continue
            score.total += 1
            if result.correct:
                score.correct += 1
        return sorted(scores.values(), key=lambda item: item.topic)

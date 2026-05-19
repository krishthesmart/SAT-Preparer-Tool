from __future__ import annotations

import argparse
from pathlib import Path

from sat_agent.agent import SATPracticeAgent


def main() -> None:
    parser = argparse.ArgumentParser(description="SAT paper reader and topic grading agent")
    parser.add_argument("--papers", default="data/papers", help="Directory containing SAT papers")
    parser.add_argument("--count", type=int, default=10, help="Number of questions to ask")
    parser.add_argument("--all", action="store_true", help="Ask every loaded question")
    parser.add_argument("--topic", help="Only ask questions from this topic")
    parser.add_argument("--list-topics", action="store_true", help="Show detected topics and exit")
    parser.add_argument("--list-papers", action="store_true", help="Show loaded paper files and exit")
    parser.add_argument("--seed", type=int, help="Shuffle seed for repeatable quizzes")
    args = parser.parse_args()

    agent = SATPracticeAgent(Path(args.papers), seed=args.seed)
    questions = agent.ingest()

    if args.list_papers:
        print(f"Loaded {len(questions)} questions from these papers:")
        for source in sorted({question.source for question in questions}):
            total = sum(1 for question in questions if question.source == source)
            print(f"- {source}: {total} questions")
        return

    if args.list_topics:
        print(f"Loaded {len(questions)} questions.")
        for topic in agent.topics():
            total = sum(1 for question in questions if question.topic == topic)
            print(f"- {topic}: {total}")
        return

    count = None if args.all else args.count
    report = agent.run_interactive_quiz(count=count, topic=args.topic)
    print("\nTopic scores")
    print("------------")
    for score in report.topic_scores():
        if score.total:
            print(
                f"{score.topic}: {score.correct}/{score.total} "
                f"({score.percent}%) - {score.grade}"
            )
        else:
            print(f"{score.topic}: {score.ungraded} ungraded - {score.grade}")


if __name__ == "__main__":
    main()

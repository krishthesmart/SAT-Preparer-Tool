# SAT Practice Agent

This local agent reads SAT question papers, extracts multiple-choice questions, detects a topic for each question, quizzes the student, and grades performance by topic.

## What it does

- Reads all `.txt` and `.md` papers from `data/papers`, including subfolders.
- Reads `.pdf` papers when `pypdf` is installed.
- Extracts questions with `A` through `D` choices.
- Uses answer keys when the paper includes them.
- Tags each question as Algebra, Advanced Math, Problem Solving and Data Analysis, Geometry and Trigonometry, Reading and Writing, or General SAT.
- Reports a score and grade for every topic attempted.

## Paper format

Add all released past-paper files to `data/papers`. You can organize them in subfolders, for example:

```text
data/papers/
  2018/
    test-1.txt
    test-2.txt
  2019/
    test-3.pdf
```

A simple supported text format is:

```text
Question 1. Question text here?
A. First choice
B. Second choice
C. Third choice
D. Fourth choice
Answer: 1 B
```

You can also use an answer key line:

```text
Answer Key: 1:B, 2:C, 3:A
```

## Run

```bash
python -m sat_agent.cli --list-topics
python -m sat_agent.cli --list-papers
python -m sat_agent.cli --count 5
python -m sat_agent.cli --all
python -m sat_agent.cli --topic "Algebra" --count 10
```

## Run the UI

```bash
python -m sat_agent.web_server --host 127.0.0.1 --port 8765
```

Then open:

```text
http://127.0.0.1:8765
```

The UI shows all loaded papers, topic filters, quiz controls, question choices, feedback, and final topic scores.

Quiz flow:

- Questions are randomized.
- The topic is shown at the top of each question.
- The count field means questions per topic and defaults to 20.
- With all topics selected, the app asks a randomized block for one topic, shows that topic grade, then continues to the next randomized topic block.
- With a single topic selected, the app grades that topic after each block.

Use **Fetch official SAT papers** in the UI to download official SAT paper-practice PDFs and scoring guides from College Board:

```text
https://satsuite.collegeboard.org/practice/practice-tests/paper
```

Fetched files are saved under `data/papers/official-college-board`. The scoring guides are used as answer keys for grading.

For PDF support:

```bash
python -m pip install pypdf
```

## Test

```bash
python -m pytest
```

If `pytest` is unavailable, the app can still run with Python's standard library; install `pytest` only for the test suite.

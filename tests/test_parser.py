from pathlib import Path

from sat_agent.parser import parse_questions
from sat_agent.reader import read_papers


def test_parse_questions_with_answer_key() -> None:
    text = """
Question 1. A linear equation has a slope of 2. Which expression is correct?
A. y = 2x
B. y = x + 2
C. y = 4x
D. y = 2
Answer: 1 A
"""

    questions = parse_questions(Path("paper.txt"), text)

    assert len(questions) == 1
    assert questions[0].id == "1"
    assert questions[0].answer == "A"
    assert questions[0].topic == "Algebra"
    assert questions[0].choices["A"] == "y = 2x"


def test_parse_inline_answer_key() -> None:
    text = """
1. A triangle has angles of 30 and 60 degrees. What is the third angle?
A. 30
B. 60
C. 90
D. 120

Answer Key: 1:C
"""

    questions = parse_questions(Path("paper.txt"), text)

    assert len(questions) == 1
    assert questions[0].answer == "C"
    assert questions[0].topic == "Geometry and Trigonometry"


def test_reader_loads_nested_papers(tmp_path: Path) -> None:
    nested = tmp_path / "released" / "math"
    nested.mkdir(parents=True)
    paper = nested / "paper.txt"
    paper.write_text(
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

    papers = read_papers(tmp_path)

    assert list(papers) == [paper]
    assert "Which linear equation" in papers[paper]


def test_parse_official_pdf_style_questions() -> None:
    text = """
Module
1
Reading and Writing
1
The spacecraft OSIRIS-REx briefly made contact with an asteroid and successfully
_______ a sample of the surface.
Which choice completes the text with the most logical and precise word or phrase?
A) attached
B) collected
C) followed
D) replaced
2
Research suggests that the Moon's surface may not accurately _______ early impact events.
Which choice completes the text with the most logical and precise word or phrase?
A) reflect
B) receive
C) evaluate
D) mimic
"""

    questions = parse_questions(Path("sat-practice-test-4-digital.pdf"), text)

    assert len(questions) == 2
    assert questions[0].prompt.startswith("The spacecraft OSIRIS-REx")
    assert questions[0].choices["B"] == "collected"
    assert questions[1].choices["A"] == "reflect"


def test_reading_question_with_function_word_stays_reading() -> None:
    text = """
1
Poetry in Classical Nahuatl relies on a device whose function is both formal and ritual.
Which statement about the device is most strongly supported by the text?
A) It is always easy to interpret.
B) It appears only in modern poetry.
C) Its meaning can depend on cultural context.
D) Its function is unrelated to verse.
Answer: 1 C
"""

    questions = parse_questions(Path("paper.txt"), text)

    assert len(questions) == 1
    assert questions[0].topic == "Reading and Writing"


def test_fraction_inside_prompt_does_not_split_question() -> None:
    text = """
22
The floor of a ballroom has an area of 600 square meters. An architect creates a
scale model of the floor of the ballroom, where the length of each side of the model is
1
10
times the length of the corresponding side of the actual floor of the ballroom.
What is the area, in square meters, of the scale model?
A) 6
B) 10
C) 60
D) 150
23
Which of the following equations represents a circle?
A) x = 1
B) x = 2
C) x = 3
D) x = 4
"""

    questions = parse_questions(Path("paper.txt"), text)

    assert len(questions) == 2
    assert questions[0].id == "22"
    assert questions[0].prompt.startswith("The floor of a ballroom")
    assert "1\n10\ntimes" in questions[0].prompt
    assert questions[0].choices["D"] == "150"


def test_module_number_line_is_not_question_start() -> None:
    text = """
Module
1
- --- --
20
First valid question?
A) One
B) Two
C) Three
D) Four
21
Second valid question?
A) One
B) Two
C) Three
D) Four
"""

    questions = parse_questions(Path("paper.txt"), text)

    assert [question.id for question in questions] == ["20", "21"]


def test_page_number_before_module_is_not_question_start() -> None:
    text = """
38
Module
1
- --- --
20
First valid question?
A) One
B) Two
C) Three
D) Four
21
Second valid question?
A) One
B) Two
C) Three
D) Four
"""

    questions = parse_questions(Path("paper.txt"), text)

    assert [question.id for question in questions] == ["20", "21"]


def test_missing_graph_question_is_skipped() -> None:
    text = """
1
The graph shows the relationship between x and y. Based on the graph, what is
the value of y when x is 4?
A) 2
B) 4
C) 6
D) 8
2
What is 2 + 2?
A) 1
B) 2
C) 3
D) 4
"""

    questions = parse_questions(Path("paper.txt"), text)

    assert len(questions) == 1
    assert questions[0].id == "2"


def test_text_extracted_table_question_is_kept() -> None:
    text = """
1
The table shows values of x and y.
x 1 2 3 4
y 2 4 6 8
Based on the table, what is y when x is 4?
A) 2
B) 4
C) 6
D) 8
"""

    questions = parse_questions(Path("paper.txt"), text)

    assert len(questions) == 1
    assert questions[0].id == "1"


def test_pdf_footer_is_removed_from_choice_text() -> None:
    text = """
1
What is f(0)?
A) 0
B) 1
C) 27
D) 270 Unauthorized copying or reuse of any part of this page is illegal. 41 CONTINUE
"""

    questions = parse_questions(Path("paper.txt"), text)

    assert len(questions) == 1
    assert questions[0].choices["D"] == "270"


def test_text_table_does_not_attach_image_when_table_data_is_present() -> None:
    text = """
1
x f(x)
0 9
1 3
2 5
3 7
For the linear function f, the table shows three values of x and their
corresponding values of f(x). Which equation defines f(x)?
A) f(x)=x+1
B) f(x)=2x+1
C) f(x)=3x+1
D) f(x)=4x+1
"""

    questions = parse_questions(
        Path("paper.txt"),
        text,
        page_markers={0: 1},
        page_images={1: "/generated/example.png"},
    )

    assert len(questions) == 1
    assert questions[0].image is None

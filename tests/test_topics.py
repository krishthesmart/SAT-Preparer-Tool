from sat_agent.topics import classify_topic


def test_equivalent_expression_is_advanced_math() -> None:
    topic = classify_topic("Which expression is equivalent to xxy654++ ?")

    assert topic == "Advanced Math"


def test_quadratic_equation_is_advanced_math() -> None:
    topic = classify_topic("Which quadratic equation has exactly one distinct real solution?")

    assert topic == "Advanced Math"


def test_linear_slope_question_is_algebra() -> None:
    topic = classify_topic("For the linear function f, the graph has a slope of 7.")

    assert topic == "Algebra"


def test_histogram_question_is_data_analysis() -> None:
    topic = classify_topic("The histogram summarizes data set A for 50 players.")

    assert topic == "Problem Solving and Data Analysis"


def test_triangle_question_is_geometry() -> None:
    topic = classify_topic("In triangle XYZ, angle X is 90 degrees.")

    assert topic == "Geometry and Trigonometry"

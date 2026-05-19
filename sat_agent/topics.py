from __future__ import annotations

import re


TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Algebra": (
        "equation",
        "linear",
        "variable",
        "slope",
        "intercept",
        "system",
        "inequality",
        "line",
    ),
    "Advanced Math": (
        "polynomial",
        "quadratic",
        "exponential",
        "radical",
        "rational expression",
        "factor",
        "vertex",
        "expression",
        "equivalent",
        "distinct real solution",
        "maximum value",
        "minimum value",
    ),
    "Problem Solving and Data Analysis": (
        "percent",
        "ratio",
        "mean",
        "median",
        "table",
        "graph",
        "dot plot",
        "scatterplot",
        "histogram",
        "line of best fit",
        "data set",
        "average",
        "probability",
        "sample",
        "survey",
    ),
    "Geometry and Trigonometry": (
        "triangle",
        "circle",
        "rectangle",
        "rectangular prism",
        "angle",
        "area",
        "volume",
        "radius",
        "diameter",
        "sin",
        "cos",
        "tan",
    ),
    "Reading and Writing": (
        "passage",
        "author",
        "sentence",
        "paragraph",
        "claim",
        "evidence",
        "grammar",
        "punctuation",
        "transition",
        "text",
        "poem",
        "poetry",
        "novel",
        "story",
        "statement",
        "supported",
        "main purpose",
        "logically completes",
    ),
}

READING_PHRASES = (
    "which choice",
    "which statement",
    "the text",
    "the passage",
    "the poem",
    "best states",
    "best describes",
    "most strongly supported",
    "main purpose",
    "logically completes",
)

GEOMETRY_PHRASES = (
    "triangle",
    "circle",
    "rectangle",
    "rectangular prism",
    "angle",
    "area",
    "volume",
    "radius",
    "diameter",
    "hypotenuse",
    "similar",
    "congruent",
    "sin",
    "cos",
    "tan",
)

DATA_PHRASES = (
    "percent",
    "ratio",
    "mean",
    "median",
    "average",
    "probability",
    "sample",
    "survey",
    "dot plot",
    "scatterplot",
    "histogram",
    "line of best fit",
    "data set",
    "population",
    "census",
)

ADVANCED_MATH_PHRASES = (
    "quadratic",
    "polynomial",
    "exponential",
    "radical",
    "rational expression",
    "which expression is equivalent",
    "expression is equivalent",
    "equivalent expression",
    "distinct real solution",
    "positive solution",
    "maximum value",
    "minimum value",
    "vertex",
    "factor",
)

ALGEBRA_PHRASES = (
    "linear",
    "slope",
    "intercept",
    "system of equations",
    "linear equations",
    "line ",
    "inequality",
)


def classify_topic(text: str) -> str:
    normalized = text.lower()
    if any(phrase in normalized for phrase in READING_PHRASES):
        return "Reading and Writing"

    if any(phrase in normalized for phrase in GEOMETRY_PHRASES):
        return "Geometry and Trigonometry"
    if any(phrase in normalized for phrase in DATA_PHRASES):
        return "Problem Solving and Data Analysis"
    if any(phrase in normalized for phrase in ADVANCED_MATH_PHRASES):
        return "Advanced Math"
    if any(phrase in normalized for phrase in ALGEBRA_PHRASES):
        return "Algebra"
    if _looks_like_math_expression(normalized):
        return "Advanced Math"

    matches: dict[str, int] = {}
    for topic, keywords in TOPIC_KEYWORDS.items():
        count = 0
        for keyword in keywords:
            pattern = r"\b" + re.escape(keyword.lower()) + r"\b"
            count += len(re.findall(pattern, normalized))
        if count:
            matches[topic] = count

    if not matches:
        return "General SAT"
    return max(matches.items(), key=lambda item: item[1])[0]


def _looks_like_math_expression(text: str) -> bool:
    if re.search(r"\b[fg]\s*\(?x\)?", text):
        return True
    if re.search(r"\b[xy]\s*[+\-=]", text):
        return True
    if re.search(r"[+\-=]\s*[xy]\b", text):
        return True
    if re.search(r"\b[xy]\d+\b", text):
        return True
    return False

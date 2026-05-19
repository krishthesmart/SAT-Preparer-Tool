from __future__ import annotations

import re
from pathlib import Path

from sat_agent.models import Question
from sat_agent.topics import classify_topic


QUESTION_START_RE = re.compile(r"(?m)^\s*(?:Question\s*)?(\d{1,3})(?:[\).:-]\s+|\s*$)")
CHOICE_RE = re.compile(r"(?m)^\s*([A-D])[\).]\s+(.+?)(?=^\s*[A-D][\).]\s+|\Z)", re.S)
ANSWER_RE = re.compile(
    r"(?im)^\s*(?:Answer|Correct\s+Answer|Ans)\s*[:\-]?\s*(\d{1,3})?\s*([A-D])\s*$"
)


def parse_questions(
    source: Path,
    text: str,
    page_markers: dict[int, int] | None = None,
    page_images: dict[int, str] | None = None,
) -> list[Question]:
    answers = _extract_answer_key(text)
    blocks = _split_question_blocks(text)
    questions: list[Question] = []

    for number, block_start, block in blocks:
        choices = _extract_choices(block)

        prompt = CHOICE_RE.split(block, maxsplit=1)[0].strip()
        prompt = QUESTION_START_RE.sub("", prompt, count=1).strip()
        if len(choices) != 4 or not prompt:
            continue
        page = _page_for_offset(page_markers or {}, block_start)
        image = (page_images or {}).get(page) if page and _should_show_visual(prompt) else None
        if _requires_missing_visual(prompt) and not image:
            continue
        answer = answers.get(number)
        combined_text = " ".join([prompt, *choices.values()])

        questions.append(
            Question(
                id=str(number),
                prompt=prompt,
                choices=choices,
                answer=answer,
                topic=classify_topic(combined_text),
                source=str(source),
                page=page,
                image=image,
            )
        )

    return questions


def _split_question_blocks(text: str) -> list[tuple[int, int, str]]:
    matches = _question_start_matches(text)
    blocks: list[tuple[int, int, str]] = []
    for index, match in enumerate(matches):
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        blocks.append((int(match.group(1)), start, text[start:end].strip()))
    return blocks


def _question_start_matches(text: str) -> list[re.Match[str]]:
    matches = list(QUESTION_START_RE.finditer(text))
    if not matches:
        return []

    filtered: list[re.Match[str]] = []
    previous_number: int | None = None
    for match in matches:
        number = int(match.group(1))
        if _is_module_number_line(text, match) or _is_page_number_before_module(text, match):
            continue
        if previous_number is None or number == previous_number + 1 or _looks_like_module_reset(text, match, number):
            filtered.append(match)
            previous_number = number
    return filtered


def _is_module_number_line(text: str, match: re.Match[str]) -> bool:
    previous = text[: match.start()].splitlines()
    for line in reversed(previous):
        stripped = line.strip().lower()
        if not stripped:
            continue
        return stripped == "module"
    return False


def _is_page_number_before_module(text: str, match: re.Match[str]) -> bool:
    following = text[match.end() :].splitlines()
    for line in following:
        stripped = line.strip().lower()
        if not stripped:
            continue
        return stripped == "module"
    return False


def _looks_like_module_reset(text: str, match: re.Match[str], number: int) -> bool:
    if number != 1:
        return False
    context = text[max(0, match.start() - 250) : match.start()].lower()
    return "module" in context or "directions" in context


def _extract_choices(block: str) -> dict[str, str]:
    choices: dict[str, str] = {}
    for match in CHOICE_RE.finditer(block.strip()):
        label = match.group(1).upper()
        value = " ".join(match.group(2).split())
        value = re.sub(r"\s*(?:Answer|Correct Answer|Ans)\s*[:\-]?.*$", "", value, flags=re.I)
        value = _clean_pdf_artifacts(value)
        choices[label] = value.strip()
    return choices


def _clean_pdf_artifacts(text: str) -> str:
    text = re.sub(r"\s*Unauthorized copying or reuse of any part of this page is illegal\..*$", "", text, flags=re.I)
    text = re.sub(r"\s*CONTINUE\s+\d+\s+Module\s+\d+.*$", "", text, flags=re.I)
    text = re.sub(r"\s*\d+\s+CONTINUE\s*$", "", text, flags=re.I)
    return text.strip()


VISUAL_REFERENCE_RE = re.compile(
    r"\b("
    r"graph|figure|diagram|dot plot|scatterplot|histogram|box plot|line plot|"
    r"table|shown|above|below|following data|data display"
    r")\b",
    re.I,
)

IMAGE_NEEDED_RE = re.compile(
    r"\b("
    r"graph|figure|diagram|dot plot|scatterplot|histogram|box plot|line plot|"
    r"shown|above|below|data display"
    r")\b",
    re.I,
)


def _requires_missing_visual(prompt: str) -> bool:
    if not _has_visual_reference(prompt):
        return False

    return not _has_extracted_table_like_text(prompt)


def _has_visual_reference(prompt: str) -> bool:
    return bool(VISUAL_REFERENCE_RE.search(prompt))


def _has_extracted_table_like_text(prompt: str) -> bool:
    numeric_tokens = re.findall(r"\b\d+(?:\.\d+)?\b", prompt)
    line_count = len([line for line in prompt.splitlines() if line.strip()])
    return len(numeric_tokens) >= 8 and line_count >= 4


def _should_show_visual(prompt: str) -> bool:
    if not IMAGE_NEEDED_RE.search(prompt):
        return False
    if "table" in prompt.lower() and _has_extracted_table_like_text(prompt):
        return False
    return True


def _page_for_offset(page_markers: dict[int, int], offset: int) -> int | None:
    page = None
    for marker_offset, marker_page in sorted(page_markers.items()):
        if marker_offset <= offset:
            page = marker_page
        else:
            break
    return page


def _extract_answer_key(text: str) -> dict[int, str]:
    answers: dict[int, str] = {}
    for match in ANSWER_RE.finditer(text):
        number, letter = match.groups()
        if number:
            answers[int(number)] = letter.upper()

    key_line = re.search(r"(?im)^\s*Answer\s+Key\s*[:\-]\s*(.+)$", text)
    if key_line:
        for number, letter in re.findall(r"(\d{1,3})\s*[:\-]\s*([A-D])", key_line.group(1), re.I):
            answers[int(number)] = letter.upper()

    return answers

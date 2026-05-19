from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen


OFFICIAL_SAT_PAPER_TESTS_URL = "https://satsuite.collegeboard.org/practice/practice-tests/paper"
USER_AGENT = "SATPracticeAgent/1.0"


@dataclass(frozen=True)
class WebPaper:
    title: str
    url: str


@dataclass(frozen=True)
class FetchSummary:
    source_url: str
    discovered: int
    downloaded: list[str]
    skipped: list[str]


class LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        values = dict(attrs)
        self._href = values.get("href")
        self._text = []

    def handle_data(self, data: str) -> None:
        if self._href:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() != "a" or not self._href:
            return
        text = " ".join(" ".join(self._text).split())
        self.links.append((self._href, text))
        self._href = None
        self._text = []


def fetch_official_sat_papers(destination: Path, max_files: int | None = None) -> FetchSummary:
    html = _fetch_text(OFFICIAL_SAT_PAPER_TESTS_URL)
    papers = [
        *discover_official_sat_papers(html, OFFICIAL_SAT_PAPER_TESTS_URL),
        *discover_official_sat_scoring_guides(html, OFFICIAL_SAT_PAPER_TESTS_URL),
    ]
    if max_files is not None:
        papers = papers[:max_files]

    destination.mkdir(parents=True, exist_ok=True)
    downloaded: list[str] = []
    skipped: list[str] = []

    for paper in papers:
        filename = _filename_from_url(paper.url)
        target = destination / filename
        relative = str(target)
        if target.exists() and target.stat().st_size > 0:
            skipped.append(relative)
            continue
        target.write_bytes(_fetch_bytes(paper.url))
        downloaded.append(relative)

    return FetchSummary(
        source_url=OFFICIAL_SAT_PAPER_TESTS_URL,
        discovered=len(papers),
        downloaded=downloaded,
        skipped=skipped,
    )


def discover_official_sat_papers(html: str, base_url: str) -> list[WebPaper]:
    parser = LinkParser()
    parser.feed(html)
    papers: list[WebPaper] = []
    seen: set[str] = set()

    for href, text in parser.links:
        url = urljoin(base_url, href)
        if not _is_official_sat_test_pdf(url, text):
            continue
        if url in seen:
            continue
        seen.add(url)
        papers.append(WebPaper(title=text or Path(urlparse(url).path).name, url=url))

    return papers


def discover_official_sat_scoring_guides(html: str, base_url: str) -> list[WebPaper]:
    parser = LinkParser()
    parser.feed(html)
    papers: list[WebPaper] = []
    seen: set[str] = set()

    for href, text in parser.links:
        url = urljoin(base_url, href)
        if not _is_official_sat_scoring_pdf(url, text):
            continue
        if url in seen:
            continue
        seen.add(url)
        papers.append(WebPaper(title=text or Path(urlparse(url).path).name, url=url))

    return papers


def _is_official_sat_test_pdf(url: str, text: str) -> bool:
    parsed = urlparse(url)
    path = parsed.path.lower()
    label = text.lower()
    if parsed.netloc and not parsed.netloc.endswith("collegeboard.org"):
        return False
    if not path.endswith(".pdf"):
        return False
    if "sat-practice-test-" not in path:
        return False
    if any(blocked in path for blocked in ("scoring", "answer-explanations", "essay", "psat")):
        return False
    if any(blocked in label for blocked in ("scoring", "answer explanations", "essay", "psat")):
        return False
    return "sat practice test" in label or "sat-practice-test-" in path


def _is_official_sat_scoring_pdf(url: str, text: str) -> bool:
    parsed = urlparse(url)
    path = parsed.path.lower()
    label = text.lower()
    if parsed.netloc and not parsed.netloc.endswith("collegeboard.org"):
        return False
    if not path.endswith(".pdf"):
        return False
    if "scoring-sat-practice-test-" not in path:
        return False
    if "psat" in path or "psat" in label:
        return False
    return "scoring" in label or "scoring-sat-practice-test-" in path


def _filename_from_url(url: str) -> str:
    filename = Path(urlparse(url).path).name
    safe = "".join(char for char in filename if char.isalnum() or char in {"-", "_", "."})
    if not safe:
        raise ValueError(f"Could not determine filename from {url}")
    return safe


def _fetch_text(url: str) -> str:
    return _fetch_bytes(url).decode("utf-8", errors="replace")


def _fetch_bytes(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=45) as response:
        return response.read()

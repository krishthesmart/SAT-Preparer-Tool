from __future__ import annotations

from pathlib import Path

from sat_agent.pdf_assets import read_pdf_with_page_markers


SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf"}


def read_paper(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md"}:
        return path.read_text(encoding="utf-8")
    if suffix == ".pdf":
        return _read_pdf(path)
    raise ValueError(f"Unsupported paper format: {path.suffix}")


def read_papers(directory: Path) -> dict[Path, str]:
    if not directory.exists():
        raise FileNotFoundError(f"Paper directory does not exist: {directory}")

    papers: dict[Path, str] = {}
    for path in iter_paper_paths(directory):
        papers[path] = read_paper(path)
    return papers


def iter_paper_paths(directory: Path) -> list[Path]:
    if not directory.exists():
        raise FileNotFoundError(f"Paper directory does not exist: {directory}")
    return [
        path
        for path in sorted(directory.rglob("*"))
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    ]


def _read_pdf(path: Path) -> str:
    try:
        text, _ = read_pdf_with_page_markers(path)
        return text
    except ImportError as exc:
        raise RuntimeError(
            "PDF reading requires pypdf. Install it with: python -m pip install pypdf"
        ) from exc

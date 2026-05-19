from __future__ import annotations

import hashlib
from pathlib import Path


def read_pdf_with_page_markers(path: Path) -> tuple[str, dict[int, int]]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    chunks: list[str] = []
    markers: dict[int, int] = {}
    offset = 0

    for page_index, page in enumerate(reader.pages, start=1):
        markers[offset] = page_index
        text = page.extract_text() or ""
        chunk = text + "\n"
        chunks.append(chunk)
        offset += len(chunk)

    return "".join(chunks), markers


def extract_pdf_page_images(path: Path, output_root: Path, url_prefix: str) -> dict[int, str]:
    try:
        return _render_pdf_pages_with_pymupdf(path, output_root, url_prefix)
    except ImportError:
        return _extract_embedded_page_images(path, output_root, url_prefix)


def _render_pdf_pages_with_pymupdf(path: Path, output_root: Path, url_prefix: str) -> dict[int, str]:
    import fitz

    doc_id = hashlib.sha1(str(path.resolve()).encode("utf-8")).hexdigest()[:12]
    output_dir = output_root / doc_id
    output_dir.mkdir(parents=True, exist_ok=True)
    images: dict[int, str] = {}

    with fitz.open(path) as document:
        for page_index in range(document.page_count):
            page_number = page_index + 1
            page = document.load_page(page_index)
            clip = _visual_clip_rect(page)
            if clip is None:
                continue

            filename = f"page-{page_number}-visual.png"
            target = output_dir / filename
            if not target.exists():
                pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=clip, alpha=False)
                pixmap.save(target)
            images[page_number] = f"{url_prefix}/{doc_id}/{filename}"

    return images


def _visual_clip_rect(page: object) -> object | None:
    import fitz

    rects = []
    for drawing in page.get_drawings():
        rect = drawing.get("rect")
        if rect is None:
            continue
        width = rect.width
        height = rect.height
        area = rect.get_area()
        if area < 20:
            continue
        if width > page.rect.width * 0.75 and height < 8:
            continue
        if height > page.rect.height * 0.8 and width < 8:
            continue
        rects.append(rect)

    if not rects:
        return None

    components: list[list[object]] = []
    for rect in rects:
        inflated = fitz.Rect(rect)
        inflated.x0 -= 18
        inflated.y0 -= 18
        inflated.x1 += 18
        inflated.y1 += 18

        matches = [component for component in components if any(inflated.intersects(existing) for existing in component)]
        if not matches:
            components.append([rect])
            continue

        merged = [rect]
        for component in matches:
            merged.extend(component)
            components.remove(component)
        components.append(merged)

    def component_rect(component: list[object]) -> object:
        result = fitz.Rect(component[0])
        for rect in component[1:]:
            result.include_rect(rect)
        return result

    candidates = []
    for component in components:
        rect = component_rect(component)
        area = rect.get_area()
        if area < 1000:
            continue
        if rect.width < 40 or rect.height < 30:
            continue
        candidates.append(rect)

    if not candidates:
        return None

    clip = max(candidates, key=lambda rect: rect.get_area())
    clip.x0 = max(0, clip.x0 - 45)
    clip.y0 = max(0, clip.y0 - 55)
    clip.x1 = min(page.rect.x1, clip.x1 + 45)
    clip.y1 = min(page.rect.y1, clip.y1 + 45)
    return clip


def _extract_embedded_page_images(path: Path, output_root: Path, url_prefix: str) -> dict[int, str]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    doc_id = hashlib.sha1(str(path.resolve()).encode("utf-8")).hexdigest()[:12]
    output_dir = output_root / doc_id
    output_dir.mkdir(parents=True, exist_ok=True)
    images: dict[int, str] = {}

    for page_index, page in enumerate(reader.pages, start=1):
        try:
            page_images = list(page.images)
        except Exception:
            continue
        if not page_images:
            continue

        image = page_images[0]
        extension = _image_extension(image.name)
        filename = f"page-{page_index}{extension}"
        target = output_dir / filename
        if not target.exists():
            target.write_bytes(image.data)
        images[page_index] = f"{url_prefix}/{doc_id}/{filename}"

    return images


def _image_extension(name: str) -> str:
    suffix = Path(name).suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        return suffix
    return ".png"

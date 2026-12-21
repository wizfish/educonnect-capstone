from pathlib import Path


def parse_pdf(path: Path) -> list[dict]:
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz

    pages = []
    with fitz.open(str(path)) as document:
        for page_number, page in enumerate(document, start=1):
            text = (page.get_text("text") or "").strip()
            pages.append({"page": page_number, "text": text})
    return pages


def parse_pptx(path: Path) -> list[dict]:
    from pptx import Presentation

    presentation = Presentation(str(path))
    pages = []
    for slide_number, slide in enumerate(presentation.slides, start=1):
        parts = []
        for shape in slide.shapes:
            if hasattr(shape, "text"):
                value = (shape.text or "").strip()
                if value:
                    parts.append(value)
        pages.append({"page": slide_number, "text": "\n".join(parts).strip()})
    return pages


def parse_docx(path: Path) -> list[dict]:
    from docx import Document

    document = Document(str(path))
    parts = []
    for paragraph in document.paragraphs:
        value = (paragraph.text or "").strip()
        if value:
            parts.append(value)

    for table in document.tables:
        for row in table.rows:
            values = [cell.text.strip() for cell in row.cells]
            if any(values):
                parts.append(" | ".join(values))

    text = "\n".join(parts).strip()
    return [{"page": None, "section": None, "text": text}]


def parse_document(path: Path) -> list[dict]:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return parse_pdf(path)
    if suffix == ".pptx":
        return parse_pptx(path)
    if suffix == ".docx":
        return parse_docx(path)
    raise ValueError(f"Unsupported file type: {path.suffix}")

import csv
import json
from pathlib import Path

from .chunker import build_chunks
from .parsers import parse_document

PROJECT_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
MANIFEST_PATH = RAW_DIR / "manifest.csv"


def load_manifest(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def run_ingestion() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest(MANIFEST_PATH)

    all_documents = []
    all_chunks = []
    report_lines = [
        "EduConnect ingestion report",
        f"Manifest entries: {len(manifest)}",
        "",
    ]

    for row in manifest:
        doc_id = row["doc_id"].strip()
        course_id = row["course_id"].strip()
        title = row["title"].strip()
        file_name = row["file_name"].strip()
        file_path = RAW_DIR / file_name

        if not file_path.exists():
            raise FileNotFoundError(f"Missing source file: {file_path}")

        pages = parse_document(file_path)
        non_empty_pages = sum(1 for page in pages if (page.get("text") or "").strip())
        short_pages = [
            page.get("page")
            for page in pages
            if len((page.get("text") or "").strip()) < 50
        ]

        chunks = build_chunks(
            pages=pages,
            doc_id=doc_id,
            course_id=course_id,
            title=title,
        )

        document_record = {
            "doc_id": doc_id,
            "course_id": course_id,
            "title": title,
            "file_name": file_name,
            "format": row.get("format", "").strip(),
            "page_count": len(pages),
            "non_empty_pages": non_empty_pages,
            "short_pages": len(short_pages),
            "chunk_count": len(chunks),
            "approved_by": row.get("approved_by", "").strip(),
            "approval_date": row.get("approval_date", "").strip(),
            "notes": row.get("notes", "").strip(),
        }

        all_documents.append(document_record)
        all_chunks.extend(chunks)

        report_lines.extend(
            [
                f"Document: {doc_id} | Course: {course_id}",
                f"  Title: {title}",
                f"  File: {file_name}",
                f"  Pages: {len(pages)}",
                f"  Non-empty pages: {non_empty_pages}",
                f"  Pages under 50 characters: {len(short_pages)}",
                f"  Chunks: {len(chunks)}",
                "",
            ]
        )

    documents_path = PROCESSED_DIR / "documents.json"
    chunks_path = PROCESSED_DIR / "chunks.jsonl"
    report_path = PROCESSED_DIR / "ingest_report.txt"

    documents_path.write_text(
        json.dumps(all_documents, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    with chunks_path.open("w", encoding="utf-8", newline="\n") as handle:
        for chunk in all_chunks:
            handle.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    report_lines.extend(
        [
            f"Total documents: {len(all_documents)}",
            f"Total chunks: {len(all_chunks)}",
        ]
    )

    report_text = "\n".join(report_lines) + "\n"
    report_path.write_text(report_text, encoding="utf-8")
    print(report_text)


if __name__ == "__main__":
    run_ingestion()

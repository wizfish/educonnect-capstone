import json
import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
INDEX_DIR = PROJECT_ROOT / "data" / "indexes"
DB_PATH = INDEX_DIR / "educonnect.db"

SCHEMA = """
CREATE TABLE documents (
    doc_id TEXT PRIMARY KEY,
    course_id TEXT NOT NULL,
    title TEXT NOT NULL,
    file_name TEXT NOT NULL,
    format TEXT,
    page_count INTEGER NOT NULL,
    non_empty_pages INTEGER NOT NULL,
    short_pages INTEGER NOT NULL,
    chunk_count INTEGER NOT NULL,
    approved_by TEXT,
    approval_date TEXT,
    notes TEXT
);

CREATE TABLE chunks (
    chunk_id TEXT PRIMARY KEY,
    doc_id TEXT NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
    course_id TEXT NOT NULL,
    title TEXT NOT NULL,
    page_start INTEGER,
    page_end INTEGER,
    section TEXT,
    text TEXT NOT NULL,
    char_count INTEGER NOT NULL,
    token_count INTEGER NOT NULL,
    ordinal INTEGER NOT NULL
);

CREATE TABLE queries_log (
    query_id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    question TEXT NOT NULL,
    course_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    top_k INTEGER NOT NULL,
    latency_ms REAL,
    result_count INTEGER,
    details_json TEXT
);

CREATE INDEX idx_documents_course ON documents(course_id);
CREATE INDEX idx_chunks_course ON chunks(course_id);
CREATE INDEX idx_chunks_doc ON chunks(doc_id);
"""


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def build_database(db_path: Path = DB_PATH) -> tuple[int, int]:
    documents_path = PROCESSED_DIR / "documents.json"
    chunks_path = PROCESSED_DIR / "chunks.jsonl"

    if not documents_path.exists() or not chunks_path.exists():
        raise FileNotFoundError("Run Step 2 ingestion before building the database.")

    documents = json.loads(documents_path.read_text(encoding="utf-8"))
    chunks = []
    with chunks_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                chunks.append(json.loads(line))

    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)

        conn.executemany(
            """
            INSERT INTO documents (
                doc_id, course_id, title, file_name, format,
                page_count, non_empty_pages, short_pages, chunk_count,
                approved_by, approval_date, notes
            ) VALUES (
                :doc_id, :course_id, :title, :file_name, :format,
                :page_count, :non_empty_pages, :short_pages, :chunk_count,
                :approved_by, :approval_date, :notes
            )
            """,
            documents,
        )

        conn.executemany(
            """
            INSERT INTO chunks (
                chunk_id, doc_id, course_id, title,
                page_start, page_end, section, text,
                char_count, token_count, ordinal
            ) VALUES (
                :chunk_id, :doc_id, :course_id, :title,
                :page_start, :page_end, :section, :text,
                :char_count, :token_count, :ordinal
            )
            """,
            chunks,
        )

        conn.commit()
    finally:
        conn.close()

    return len(documents), len(chunks)


def get_courses(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        """
        SELECT
            course_id,
            COUNT(DISTINCT doc_id) AS document_count,
            COUNT(*) AS chunk_count
        FROM chunks
        GROUP BY course_id
        ORDER BY course_id
        """
    ).fetchall()
    return [dict(row) for row in rows]


def get_documents(conn: sqlite3.Connection, course_id: str) -> list[dict]:
    rows = conn.execute(
        """
        SELECT doc_id, course_id, title, file_name, page_count, chunk_count, approved_by
        FROM documents
        WHERE course_id = ?
        ORDER BY doc_id
        """,
        (course_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def fetch_chunks(conn: sqlite3.Connection, course_id: str) -> list[dict]:
    rows = conn.execute(
        """
        SELECT
            chunk_id, doc_id, course_id, title,
            page_start, page_end, section, text,
            char_count, token_count, ordinal
        FROM chunks
        WHERE course_id = ?
        ORDER BY ordinal
        """,
        (course_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def log_query(
    conn: sqlite3.Connection,
    question: str,
    course_id: str,
    mode: str,
    top_k: int,
    latency_ms: float,
    result_count: int,
    details: dict | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO queries_log (
            question, course_id, mode, top_k,
            latency_ms, result_count, details_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            question,
            course_id,
            mode,
            top_k,
            latency_ms,
            result_count,
            json.dumps(details or {}),
        ),
    )
    conn.commit()


if __name__ == "__main__":
    document_count, chunk_count = build_database()
    print(f"Database: {DB_PATH}")
    print(f"Documents: {document_count}")
    print(f"Chunks: {chunk_count}")

    conn = connect()
    try:
        print("Courses:")
        for course in get_courses(conn):
            print(
                f"  {course['course_id']}: "
                f"{course['document_count']} document(s), "
                f"{course['chunk_count']} chunks"
            )
    finally:
        conn.close()

import argparse
import json
import time
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np

from app.db import INDEX_DIR, connect, log_query

DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDINGS_PATH = INDEX_DIR / "embeddings.npy"
EMBEDDING_IDS_PATH = INDEX_DIR / "embedding_ids.json"
EMBEDDING_META_PATH = INDEX_DIR / "embedding_meta.json"

WINDOW_WORDS = 180
WINDOW_OVERLAP_WORDS = 40
BATCH_SIZE = 32


def make_windows(
    text: str,
    window_words: int = WINDOW_WORDS,
    overlap_words: int = WINDOW_OVERLAP_WORDS,
) -> list[str]:
    words = (text or "").split()
    if not words:
        return []
    if window_words <= 0:
        raise ValueError("window_words must be positive")
    if overlap_words < 0 or overlap_words >= window_words:
        raise ValueError("overlap_words must be between 0 and window_words - 1")

    if len(words) <= window_words:
        return [" ".join(words)]

    windows = []
    start = 0
    while start < len(words):
        end = min(start + window_words, len(words))
        windows.append(" ".join(words[start:end]))
        if end >= len(words):
            break
        start = end - overlap_words
    return windows


def fetch_all_chunks(conn) -> list[dict]:
    rows = conn.execute(
        """
        SELECT
            chunk_id, doc_id, course_id, title,
            page_start, page_end, section, text,
            char_count, token_count, ordinal
        FROM chunks
        ORDER BY course_id, doc_id, ordinal, chunk_id
        """
    ).fetchall()
    return [dict(row) for row in rows]


def load_model(model_name: str):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model_name, device="cpu")


def build_embedding_index(model_name: str = DEFAULT_MODEL) -> dict:
    conn = connect()
    try:
        chunks = fetch_all_chunks(conn)
    finally:
        conn.close()

    if not chunks:
        raise ValueError("No chunks found in the database")

    window_texts = []
    window_owners = []

    for chunk_index, chunk in enumerate(chunks):
        for window in make_windows(chunk["text"]):
            window_texts.append(window)
            window_owners.append(chunk_index)

    if not window_texts:
        raise ValueError("No text windows were generated")

    model = load_model(model_name)
    window_vectors = model.encode(
        window_texts,
        batch_size=BATCH_SIZE,
        normalize_embeddings=True,
        show_progress_bar=True,
        convert_to_numpy=True,
    )
    window_vectors = np.asarray(window_vectors, dtype=np.float32)

    sums = np.zeros((len(chunks), window_vectors.shape[1]), dtype=np.float32)
    counts = np.zeros(len(chunks), dtype=np.float32)

    for vector_index, chunk_index in enumerate(window_owners):
        sums[chunk_index] += window_vectors[vector_index]
        counts[chunk_index] += 1.0

    if np.any(counts == 0):
        raise ValueError("At least one chunk has no embedding windows")

    chunk_vectors = sums / counts[:, None]
    norms = np.linalg.norm(chunk_vectors, axis=1, keepdims=True)
    chunk_vectors = chunk_vectors / np.where(norms == 0.0, 1.0, norms)

    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    np.save(EMBEDDINGS_PATH, chunk_vectors.astype(np.float32))

    chunk_ids = [chunk["chunk_id"] for chunk in chunks]
    EMBEDDING_IDS_PATH.write_text(
        json.dumps(chunk_ids, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    metadata = {
        "model": model_name,
        "embedding_dim": int(chunk_vectors.shape[1]),
        "chunk_count": len(chunks),
        "window_count": len(window_texts),
        "window_words": WINDOW_WORDS,
        "window_overlap_words": WINDOW_OVERLAP_WORDS,
        "normalized": True,
        "aggregation": "mean of normalized window embeddings, then re-normalized",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    EMBEDDING_META_PATH.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return metadata


class SemanticRetriever:
    def __init__(self, conn, model_name: str | None = None):
        required = (EMBEDDINGS_PATH, EMBEDDING_IDS_PATH, EMBEDDING_META_PATH)
        if not all(path.exists() for path in required):
            raise FileNotFoundError(
                "Run 'python -m app.retrieval.semantic build' first."
            )

        self.metadata = json.loads(
            EMBEDDING_META_PATH.read_text(encoding="utf-8")
        )
        self.model_name = model_name or self.metadata["model"]
        self.embeddings = np.load(EMBEDDINGS_PATH).astype(np.float32, copy=False)
        self.chunk_ids = json.loads(
            EMBEDDING_IDS_PATH.read_text(encoding="utf-8")
        )

        if self.embeddings.shape[0] != len(self.chunk_ids):
            raise ValueError(
                "Embedding row count does not match embedding_ids.json"
            )

        chunk_rows = fetch_all_chunks(conn)
        self.chunks_by_id = {
            chunk["chunk_id"]: chunk for chunk in chunk_rows
        }

        missing_ids = [
            chunk_id
            for chunk_id in self.chunk_ids
            if chunk_id not in self.chunks_by_id
        ]
        if missing_ids:
            raise ValueError(
                f"Embedding index references missing chunks: {missing_ids[:5]}"
            )

        self.indices_by_course = defaultdict(list)
        for embedding_index, chunk_id in enumerate(self.chunk_ids):
            course_id = self.chunks_by_id[chunk_id]["course_id"]
            self.indices_by_course[course_id].append(embedding_index)

        self.model = load_model(self.model_name)

    def search(
        self,
        question: str,
        course_id: str,
        top_k: int = 5,
    ) -> tuple[list[dict], float]:
        if not question or not question.strip():
            raise ValueError("question cannot be empty")
        if top_k <= 0:
            raise ValueError("top_k must be positive")

        course_indices = self.indices_by_course.get(course_id)
        if not course_indices:
            raise ValueError(f"No embeddings found for course: {course_id}")

        started = time.perf_counter()

        query_vector = self.model.encode(
            [question],
            batch_size=1,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )[0]
        query_vector = np.asarray(query_vector, dtype=np.float32)

        course_indices_array = np.asarray(course_indices, dtype=np.int64)
        scores = self.embeddings[course_indices_array] @ query_vector
        order = np.argsort(-scores, kind="stable")[:top_k]

        results = []
        for rank, local_index in enumerate(order, start=1):
            local_position = int(local_index)
            score = float(scores[local_position])
            embedding_index = int(course_indices_array[local_position])
            chunk = self.chunks_by_id[self.chunk_ids[embedding_index]]

            results.append(
                {
                    "rank": rank,
                    "chunk_id": chunk["chunk_id"],
                    "doc_id": chunk["doc_id"],
                    "course_id": chunk["course_id"],
                    "title": chunk["title"],
                    "page_start": chunk["page_start"],
                    "page_end": chunk["page_end"],
                    "score": score,
                    "text": chunk["text"],
                }
            )

        latency_ms = (time.perf_counter() - started) * 1000.0
        return results, latency_ms


def search_semantic(
    conn,
    course_id: str,
    question: str,
    top_k: int = 5,
    model_name: str | None = None,
) -> tuple[list[dict], float]:
    retriever = SemanticRetriever(conn, model_name=model_name)
    results, latency_ms = retriever.search(
        question=question,
        course_id=course_id,
        top_k=top_k,
    )

    log_query(
        conn=conn,
        question=question,
        course_id=course_id,
        mode="semantic",
        top_k=top_k,
        latency_ms=latency_ms,
        result_count=len(results),
        details={
            "result_ids": [result["chunk_id"] for result in results],
            "scores": [result["score"] for result in results],
        },
    )

    return results, latency_ms


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build and query semantic embeddings"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    build_parser = subparsers.add_parser(
        "build",
        help="Build embeddings.npy from database chunks",
    )
    build_parser.add_argument("--model", default=DEFAULT_MODEL)

    search_parser = subparsers.add_parser(
        "search",
        help="Run course-scoped semantic search",
    )
    search_parser.add_argument("course_id")
    search_parser.add_argument("query")
    search_parser.add_argument("--top-k", type=int, default=5)
    search_parser.add_argument("--json", action="store_true")

    args = parser.parse_args()

    if args.command == "build":
        metadata = build_embedding_index(model_name=args.model)
        print(f"Model: {metadata['model']}")
        print(f"Chunks embedded: {metadata['chunk_count']}")
        print(f"Windows encoded: {metadata['window_count']}")
        print(f"Embedding dimension: {metadata['embedding_dim']}")
        print(f"Saved: {EMBEDDINGS_PATH}")
        print(f"Saved: {EMBEDDING_IDS_PATH}")
        print(f"Saved: {EMBEDDING_META_PATH}")
        return

    conn = connect()
    try:
        results, latency_ms = search_semantic(
            conn=conn,
            course_id=args.course_id,
            question=args.query,
            top_k=args.top_k,
        )
    finally:
        conn.close()

    if args.json:
        print(
            json.dumps(
                {
                    "course_id": args.course_id,
                    "query": args.query,
                    "top_k": args.top_k,
                    "latency_ms": latency_ms,
                    "results": results,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    print(
        f"Course: {args.course_id} | Results: {len(results)} | "
        f"Semantic latency: {latency_ms:.2f} ms"
    )

    for result in results:
        snippet = " ".join(result["text"].split())[:280]
        print(
            f"{result['rank']}. {result['chunk_id']} | "
            f"page {result['page_start']} | cosine {result['score']:.4f}"
        )
        print(f"   {snippet}")


if __name__ == "__main__":
    main()

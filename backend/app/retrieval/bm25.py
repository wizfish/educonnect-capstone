import argparse
import json
import re
import time
import sqlite3

from rank_bm25 import BM25Okapi

from app.db import connect, fetch_chunks, log_query

TOKEN_RE = re.compile(r"[a-z0-9]+")

STOPWORDS = frozenset(
    """
    a an and are as at be been being by can could did do does for from
    had has have how if in into is it its of on only or should so than
    that the their them then there these they this those to too was
    were what when where which who why will with would your
    """.split()
)


def tokenize(text: str) -> list[str]:
    tokens = TOKEN_RE.findall((text or "").lower())
    return [token for token in tokens if len(token) > 1 and token not in STOPWORDS]


class BM25Retriever:
    def __init__(self, chunks: list[dict]):
        if not chunks:
            raise ValueError("Cannot build a BM25 index without chunks")

        self.chunks = chunks
        tokenized_corpus = [tokenize(chunk["text"]) for chunk in chunks]
        self.bm25 = BM25Okapi(tokenized_corpus)

    def search(self, question: str, top_k: int = 5) -> list[dict]:
        if top_k <= 0:
            raise ValueError("top_k must be positive")

        query_tokens = tokenize(question)
        if not query_tokens:
            return []

        scores = self.bm25.get_scores(query_tokens)
        ranked = []

        for index, raw_score in enumerate(scores):
            score = float(raw_score)
            if score > 0.0:
                ranked.append((score, self.chunks[index]["chunk_id"], index))

        ranked.sort(key=lambda item: (-item[0], item[1]))

        results = []
        for rank, (score, _, index) in enumerate(ranked[:top_k], start=1):
            chunk = self.chunks[index]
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

        return results


def search_bm25(
    conn: sqlite3.Connection,
    course_id: str,
    question: str,
    top_k: int = 5,
) -> tuple[list[dict], float]:
    chunks = fetch_chunks(conn, course_id)
    if not chunks:
        raise ValueError(f"No chunks found for course: {course_id}")

    retriever = BM25Retriever(chunks)

    started = time.perf_counter()
    results = retriever.search(question, top_k=top_k)
    latency_ms = (time.perf_counter() - started) * 1000.0

    log_query(
        conn=conn,
        question=question,
        course_id=course_id,
        mode="bm25",
        top_k=top_k,
        latency_ms=latency_ms,
        result_count=len(results),
        details={"result_ids": [result["chunk_id"] for result in results]},
    )

    return results, latency_ms


def main() -> None:
    parser = argparse.ArgumentParser(description="Run course-scoped BM25 retrieval")
    parser.add_argument("course_id", help="Course ID, for example SE101 or HIST102")
    parser.add_argument("query", help="Question or search query")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--json", action="store_true", help="Print full JSON results")
    args = parser.parse_args()

    conn = connect()
    try:
        results, latency_ms = search_bm25(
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
        f"BM25 latency: {latency_ms:.2f} ms"
    )

    for result in results:
        snippet = " ".join(result["text"].split())[:280]
        print(
            f"{result['rank']}. {result['chunk_id']} | "
            f"page {result['page_start']} | score {result['score']:.4f}"
        )
        print(f"   {snippet}")


if __name__ == "__main__":
    main()

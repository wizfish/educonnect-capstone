import argparse
import json
import time

from app.db import connect, fetch_chunks, log_query
from app.retrieval.bm25 import BM25Retriever
from app.retrieval.semantic import SemanticRetriever

DEFAULT_CANDIDATE_K = 20
DEFAULT_RRF_K = 60


class HybridRetriever:
    def __init__(
        self,
        conn,
        course_id: str,
        candidate_k: int = DEFAULT_CANDIDATE_K,
        rrf_k: int = DEFAULT_RRF_K,
        model_name: str | None = None,
    ):
        if candidate_k <= 0:
            raise ValueError("candidate_k must be positive")
        if rrf_k <= 0:
            raise ValueError("rrf_k must be positive")

        self.course_id = course_id
        self.candidate_k = candidate_k
        self.rrf_k = rrf_k

        chunks = fetch_chunks(conn, course_id)
        if not chunks:
            raise ValueError(f"No chunks found for course: {course_id}")

        self.bm25 = BM25Retriever(chunks)
        self.semantic = SemanticRetriever(conn, model_name=model_name)

    def search(self, question: str, top_k: int = 5) -> tuple[list[dict], dict]:
        if top_k <= 0:
            raise ValueError("top_k must be positive")
        if top_k > self.candidate_k:
            raise ValueError("top_k cannot be greater than candidate_k")

        started = time.perf_counter()

        bm25_started = time.perf_counter()
        bm25_results = self.bm25.search(question, top_k=self.candidate_k)
        bm25_latency_ms = (time.perf_counter() - bm25_started) * 1000.0

        semantic_results, semantic_latency_ms = self.semantic.search(
            question=question,
            course_id=self.course_id,
            top_k=self.candidate_k,
        )

        fused = {}

        for result in bm25_results:
            entry = fused.setdefault(
                result["chunk_id"],
                {
                    "chunk": result,
                    "bm25_rank": None,
                    "bm25_score": None,
                    "semantic_rank": None,
                    "semantic_score": None,
                },
            )
            entry["bm25_rank"] = result["rank"]
            entry["bm25_score"] = result["score"]

        for result in semantic_results:
            entry = fused.setdefault(
                result["chunk_id"],
                {
                    "chunk": result,
                    "bm25_rank": None,
                    "bm25_score": None,
                    "semantic_rank": None,
                    "semantic_score": None,
                },
            )
            entry["semantic_rank"] = result["rank"]
            entry["semantic_score"] = result["score"]

        for entry in fused.values():
            rrf_score = 0.0
            if entry["bm25_rank"] is not None:
                rrf_score += 1.0 / (self.rrf_k + entry["bm25_rank"])
            if entry["semantic_rank"] is not None:
                rrf_score += 1.0 / (self.rrf_k + entry["semantic_rank"])
            entry["rrf_score"] = rrf_score

        missing_rank = self.candidate_k + self.rrf_k + 1
        ranked = sorted(
            fused.values(),
            key=lambda entry: (
                -entry["rrf_score"],
                min(
                    entry["bm25_rank"]
                    if entry["bm25_rank"] is not None
                    else missing_rank,
                    entry["semantic_rank"]
                    if entry["semantic_rank"] is not None
                    else missing_rank,
                ),
                entry["chunk"]["chunk_id"],
            ),
        )

        results = []
        for rank, entry in enumerate(ranked[:top_k], start=1):
            chunk = entry["chunk"]
            results.append(
                {
                    "rank": rank,
                    "chunk_id": chunk["chunk_id"],
                    "doc_id": chunk["doc_id"],
                    "course_id": chunk["course_id"],
                    "title": chunk["title"],
                    "page_start": chunk["page_start"],
                    "page_end": chunk["page_end"],
                    "rrf_score": entry["rrf_score"],
                    "bm25_rank": entry["bm25_rank"],
                    "bm25_score": entry["bm25_score"],
                    "semantic_rank": entry["semantic_rank"],
                    "semantic_score": entry["semantic_score"],
                    "text": chunk["text"],
                }
            )

        total_ms = (time.perf_counter() - started) * 1000.0
        timings = {
            "total_ms": total_ms,
            "bm25_ms": bm25_latency_ms,
            "semantic_ms": semantic_latency_ms,
        }

        return results, timings


def search_hybrid(
    conn,
    course_id: str,
    question: str,
    top_k: int = 5,
    candidate_k: int = DEFAULT_CANDIDATE_K,
    rrf_k: int = DEFAULT_RRF_K,
    model_name: str | None = None,
) -> tuple[list[dict], dict]:
    retriever = HybridRetriever(
        conn=conn,
        course_id=course_id,
        candidate_k=candidate_k,
        rrf_k=rrf_k,
        model_name=model_name,
    )

    results, timings = retriever.search(question=question, top_k=top_k)

    log_query(
        conn=conn,
        question=question,
        course_id=course_id,
        mode="hybrid",
        top_k=top_k,
        latency_ms=timings["total_ms"],
        result_count=len(results),
        details={
            "candidate_k": candidate_k,
            "rrf_k": rrf_k,
            "timings": timings,
            "result_ids": [result["chunk_id"] for result in results],
            "rrf_scores": [result["rrf_score"] for result in results],
            "bm25_ranks": [result["bm25_rank"] for result in results],
            "semantic_ranks": [result["semantic_rank"] for result in results],
        },
    )

    return results, timings


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run course-scoped hybrid RRF retrieval"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    search_parser = subparsers.add_parser(
        "search",
        help="Run hybrid BM25 plus semantic search",
    )
    search_parser.add_argument("course_id")
    search_parser.add_argument("query")
    search_parser.add_argument("--top-k", type=int, default=5)
    search_parser.add_argument(
        "--candidate-k",
        type=int,
        default=DEFAULT_CANDIDATE_K,
    )
    search_parser.add_argument(
        "--rrf-k",
        type=int,
        default=DEFAULT_RRF_K,
    )
    search_parser.add_argument("--json", action="store_true")

    args = parser.parse_args()

    conn = connect()
    try:
        results, timings = search_hybrid(
            conn=conn,
            course_id=args.course_id,
            question=args.query,
            top_k=args.top_k,
            candidate_k=args.candidate_k,
            rrf_k=args.rrf_k,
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
                    "candidate_k": args.candidate_k,
                    "rrf_k": args.rrf_k,
                    "timings": timings,
                    "results": results,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    print(
        f"Course: {args.course_id} | Results: {len(results)} | "
        f"Hybrid latency: {timings['total_ms']:.2f} ms"
    )

    for result in results:
        if result["bm25_rank"] is not None:
            bm25_text = (
                f"#{result['bm25_rank']} ({result['bm25_score']:.4f})"
            )
        else:
            bm25_text = "-"

        if result["semantic_rank"] is not None:
            semantic_text = (
                f"#{result['semantic_rank']} "
                f"({result['semantic_score']:.4f})"
            )
        else:
            semantic_text = "-"

        snippet = " ".join(result["text"].split())[:280]

        print(
            f"{result['rank']}. {result['chunk_id']} | "
            f"page {result['page_start']} | "
            f"rrf {result['rrf_score']:.6f} | "
            f"bm25 {bm25_text} | semantic {semantic_text}"
        )
        print(f"   {snippet}")


if __name__ == "__main__":
    main()

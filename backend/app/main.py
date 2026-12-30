import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.db import connect, log_query
from app.rag.answer import generate_grounded_answer
from app.retrieval.hybrid import HybridRetriever


class SearchRequest(BaseModel):
    course_id: str = Field(..., min_length=1)
    query: str = Field(..., min_length=1)
    mode: Literal["hybrid", "bm25", "semantic"] = "hybrid"
    top_k: int = Field(5, ge=1, le=20)


class AskRequest(BaseModel):
    course_id: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1)
    top_k: int = Field(5, ge=1, le=20)


def initialize_services() -> dict:
    conn = connect()
    try:
        course_rows = conn.execute(
            "SELECT DISTINCT course_id FROM chunks ORDER BY course_id"
        ).fetchall()
        course_ids = [row["course_id"] for row in course_rows]

        if not course_ids:
            raise RuntimeError(
                "No courses found in the database. Run ingestion and database setup first."
            )

        hybrid_by_course = {}
        for course_id in course_ids:
            hybrid_by_course[course_id] = HybridRetriever(
                conn=conn,
                course_id=course_id,
            )
    finally:
        conn.close()

    return {
        "course_ids": course_ids,
        "hybrid_by_course": hybrid_by_course,
    }


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.services = initialize_services()
    yield


app = FastAPI(
    title="EduConnect API",
    version="0.2.0",
    lifespan=lifespan,
)

def get_allowed_origins() -> list[str]:
    origins = [
        'http://localhost:5173',
        'http://127.0.0.1:5173',
    ]
    extra = os.getenv('CORS_ORIGINS', '')
    for origin in extra.split(','):
        cleaned = origin.strip().rstrip('/')
        if cleaned and cleaned not in origins:
            origins.append(cleaned)
    return origins


app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_hybrid_retriever(request: Request, course_id: str) -> HybridRetriever:
    services = request.app.state.services
    retriever = services["hybrid_by_course"].get(course_id)
    if retriever is None:
        raise HTTPException(
            status_code=404,
            detail=f"Course not found: {course_id}",
        )
    return retriever


@app.get("/api/health")
def health(request: Request) -> dict:
    services = getattr(request.app.state, "services", {})
    return {
        "status": "ok",
        "service": "EduConnect",
        "version": "0.2.0",
        "courses": services.get("course_ids", []),
    }


@app.get("/api/courses")
def list_courses() -> dict:
    conn = connect()
    try:
        rows = conn.execute(
            """
            SELECT
                course_id,
                MIN(title) AS title,
                COUNT(DISTINCT doc_id) AS document_count,
                COUNT(*) AS chunk_count
            FROM chunks
            GROUP BY course_id
            ORDER BY course_id
            """
        ).fetchall()
    finally:
        conn.close()

    return {"courses": [dict(row) for row in rows]}


@app.get("/api/courses/{course_id}/documents")
def list_course_documents(course_id: str) -> dict:
    normalized_course_id = course_id.strip().upper()

    conn = connect()
    try:
        rows = conn.execute(
            """
            SELECT
                doc_id, course_id, title, file_name, format,
                page_count, chunk_count, approved_by, approval_date
            FROM documents
            WHERE course_id = ?
            ORDER BY doc_id
            """,
            (normalized_course_id,),
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        raise HTTPException(
            status_code=404,
            detail=f"Course not found: {normalized_course_id}",
        )

    return {
        "course_id": normalized_course_id,
        "documents": [dict(row) for row in rows],
    }


@app.post("/api/search")
def search(payload: SearchRequest, request: Request) -> dict:
    question = payload.query.strip()
    if not question:
        raise HTTPException(status_code=400, detail="query cannot be empty")

    course_id = payload.course_id.strip().upper()
    hybrid = get_hybrid_retriever(request, course_id)

    conn = connect()
    try:
        if payload.mode == "hybrid":
            results, timings = hybrid.search(
                question=question,
                top_k=payload.top_k,
            )
            latency_ms = timings["total_ms"]
            details = {
                "candidate_k": hybrid.candidate_k,
                "rrf_k": hybrid.rrf_k,
                "timings": timings,
                "result_ids": [result["chunk_id"] for result in results],
                "rrf_scores": [result["rrf_score"] for result in results],
                "bm25_ranks": [result["bm25_rank"] for result in results],
                "semantic_ranks": [
                    result["semantic_rank"] for result in results
                ],
            }

        elif payload.mode == "bm25":
            started = time.perf_counter()
            results = hybrid.bm25.search(
                question=question,
                top_k=payload.top_k,
            )
            latency_ms = (time.perf_counter() - started) * 1000.0
            timings = {
                "total_ms": latency_ms,
                "bm25_ms": latency_ms,
                "semantic_ms": 0.0,
            }
            details = {
                "result_ids": [result["chunk_id"] for result in results],
                "scores": [result["score"] for result in results],
            }

        else:
            results, latency_ms = hybrid.semantic.search(
                question=question,
                course_id=course_id,
                top_k=payload.top_k,
            )
            timings = {
                "total_ms": latency_ms,
                "bm25_ms": 0.0,
                "semantic_ms": latency_ms,
            }
            details = {
                "result_ids": [result["chunk_id"] for result in results],
                "scores": [result["score"] for result in results],
            }

        log_query(
            conn=conn,
            question=question,
            course_id=course_id,
            mode=payload.mode,
            top_k=payload.top_k,
            latency_ms=latency_ms,
            result_count=len(results),
            details=details,
        )
    finally:
        conn.close()

    return {
        "course_id": course_id,
        "query": question,
        "mode": payload.mode,
        "top_k": payload.top_k,
        "latency_ms": latency_ms,
        "timings": timings,
        "results": results,
    }


@app.post("/api/ask")
def ask(payload: AskRequest, request: Request) -> dict:
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="question cannot be empty")

    course_id = payload.course_id.strip().upper()
    hybrid = get_hybrid_retriever(request, course_id)

    started = time.perf_counter()
    sources, retrieval_timings = hybrid.search(
        question=question,
        top_k=payload.top_k,
    )

    result = generate_grounded_answer(
        question=question,
        course_id=course_id,
        results=sources,
        retrieval_mode="hybrid",
        timings=retrieval_timings,
        use_llm=True,
    )

    total_latency_ms = (time.perf_counter() - started) * 1000.0
    result["total_latency_ms"] = total_latency_ms

    conn = connect()
    try:
        log_query(
            conn=conn,
            question=question,
            course_id=course_id,
            mode="ask",
            top_k=payload.top_k,
            latency_ms=total_latency_ms,
            result_count=len(sources),
            details={
                "insufficient_evidence": result["insufficient_evidence"],
                "citations_valid": result["citations_valid"],
                "generation_method": result["generation_method"],
                "llm_model": result.get("llm_model"),
                "fallback_reason": result.get("fallback_reason"),
                "citation_count": len(result["citations"]),
                "result_ids": [source["chunk_id"] for source in sources],
            },
        )
    finally:
        conn.close()

    return result


FRONTEND_DIST = Path(__file__).resolve().parents[2] / 'frontend' / 'dist'

if FRONTEND_DIST.is_dir():
    assets_dir = FRONTEND_DIST / 'assets'
    if assets_dir.is_dir():
        app.mount(
            '/assets',
            StaticFiles(directory=str(assets_dir)),
            name='frontend-assets',
        )

    @app.get('/', include_in_schema=False)
    def serve_frontend_root():
        return FileResponse(str(FRONTEND_DIST / 'index.html'))

    @app.get('/{requested_path:path}', include_in_schema=False)
    def serve_frontend_path(requested_path: str):
        if requested_path.startswith('api/'):
            raise HTTPException(status_code=404, detail='Not Found')

        frontend_root = FRONTEND_DIST.resolve()
        candidate = (frontend_root / requested_path).resolve()
        try:
            candidate.relative_to(frontend_root)
        except ValueError:
            raise HTTPException(status_code=404, detail='Not Found')

        if candidate.is_file():
            return FileResponse(str(candidate))
        if candidate.suffix:
            raise HTTPException(status_code=404, detail='Not Found')
        return FileResponse(str(frontend_root / 'index.html'))

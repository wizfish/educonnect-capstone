# EduConnect

EduConnect is a course-specific academic resource retrieval and question-answering system using hybrid search and Retrieval-Augmented Generation (RAG).

Author: Fitsum Kurabachew, Adama Science and Technology University.

## Scope

The system currently covers two selected courses (formal source approval is still pending):

- `SE101`: Software Engineering, using Software Engineering: A Practitioner's Approach.
- `HIST102`: History of Ethiopia and the Horn, using the revised History module.

The corpus contains 2 documents and 912 stored chunks.

## Features

- Course-scoped search over indexed course materials, with source-review status shown in the interface.
- BM25 keyword retrieval baseline.
- Semantic retrieval using `sentence-transformers/all-MiniLM-L6-v2`.
- Hybrid retrieval using Reciprocal Rank Fusion with `k = 60`.
- Grounded question answering through an OpenAI-compatible LLM endpoint.
- Extractive fallback when the LLM is unavailable or rate-limited.
- Citation validation for chunk membership, document ID, page, exact quote, and inline marker.
- React frontend for grounded QA and search-only comparison.
- Evaluation scripts for Precision@5, Recall@5, MRR, latency, answer correctness, and citation accuracy.

## Architecture

- Backend: Python, FastAPI, SQLite, rank-bm25, sentence-transformers, httpx.
- Frontend: React and Vite.
- Storage: SQLite database at `data/indexes/educonnect.db`.
- Embeddings: `data/indexes/embeddings.npy` and related JSON index files.
- LLM: Groq model `openai/gpt-oss-20b` configured through `.env`.

## Setup

Prerequisites: Python 3.12, Node.js, npm, and Git.

Create an environment file from the example and fill in the provider key:

```powershell
Copy-Item .\.env.example .\.env
```

Install backend dependencies:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r .\backend\requirements.txt
```

Install frontend dependencies:

```powershell
Set-Location .\frontend
npm install
```

Do not commit `.env`; it is ignored by Git.

## Run the backend

```powershell
Set-Location 'C:\Users\HP\OneDrive\Desktop\educonnect'
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = '.\backend'
python -m uvicorn app.main:app --app-dir backend --port 8000
```

- API documentation: `http://127.0.0.1:8000/docs`
- Health endpoint: `http://127.0.0.1:8000/api/health`

## Run the frontend

Open a second terminal:

```powershell
Set-Location 'C:\Users\HP\OneDrive\Desktop\educonnect\frontend'
npm run dev
```

Open `http://localhost:5173`.

## API endpoints

- `GET /api/health`
- `GET /api/courses`
- `GET /api/courses/{course_id}/documents`
- `POST /api/search`
- `POST /api/ask`

## Evaluation

Run retrieval evaluation:

```powershell
Set-Location 'C:\Users\HP\OneDrive\Desktop\educonnect'
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = '.\backend'
$env:HF_HUB_OFFLINE = '1'
python .\evaluation\evaluate_retrieval.py
```

Run RAG evaluation while the backend is running:

```powershell
python .\evaluation\evaluate_rag.py
```

Resume after an interruption:

```powershell
python .\evaluation\evaluate_rag.py --resume
```

Generate charts from the committed summaries:

```powershell
python .\evaluation\make_charts.py
```

Evaluation outputs are stored in `evaluation/results/` and charts in `evaluation/figures/`.

## Project structure

- `backend/app/ingest/`: PDF parsing, chunking, and ingestion.
- `backend/app/retrieval/`: BM25, semantic, and hybrid retrieval.
- `backend/app/rag/`: grounded generation and citation validation.
- `backend/app/main.py`: FastAPI application and endpoints.
- `frontend/src/`: React user interface.
- `evaluation/`: questions, evaluation scripts, results, and charts.
- `docs/`: design decisions, results discussion, report outline, and demo checklist.

## Documentation

- `docs/results_and_discussion.md`: measured results, interpretation, and limitations.
- `docs/final_report_outline.md`: report section plan.
- `docs/demo_checklist.md`: end-to-end demonstration steps.
- `docs/decisions.md`: technical and evaluation decisions.

## Current limitations

- Only two courses and two source documents are included.
- The 40 evaluation questions are student-authored and pending lecturer review.
- The saved RAG run contains 38 extractive-fallback answers and 2 LLM answers because of provider rate limits.
- Authentication, messaging, mobile support, and all-course coverage are outside the project scope.

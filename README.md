# EduConnect

Course-specific academic resource retrieval and question-answering system using hybrid search and RAG.

## Project status

- [x] Step 0: project setup
- [ ] Step 1: corpus and manifest
- [ ] Step 2: ingestion and chunking
- [ ] Step 3: BM25 baseline

## Run the backend

cd backend
python -m uvicorn app.main:app --reload --port 8000

Open:
http://127.0.0.1:8000/docs
http://127.0.0.1:8000/api/health

# EduConnect Decisions

## Courses and corpus

- Course A: SE101 - Software Engineering
  - Document: Software Engineering: A Practitioner's Approach (9th ed.)
  - File: SE101_Pressman_Software_Engineering.pdf
  - Pages: 705
- Course B: HIST102 - History of Ethiopia and the Horn
  - Document: History Module (Revised)
  - File: HIST102_History_of_Ethiopia_and_the_Horn.pdf
  - Pages: 187
- Total stored corpus: 2 documents and 912 chunks.

## Technical decisions

- Chunk size: 650 tokens
- Chunk overlap: 120 tokens
- Retrieval depth: top 5
- Embedding model: sentence-transformers/all-MiniLM-L6-v2
- Retrieval modes: BM25, semantic, hybrid RRF
- LLM provider/model: Groq, openai/gpt-oss-20b
- Evaluation unit: page

## Non-goals

Messaging, offline learning, mobile app, all-course support, complex authentication, and analytics dashboards.

## Step 4 semantic retrieval

- Model: sentence-transformers/all-MiniLM-L6-v2
- Chunk text is split into 180-word windows with 40-word overlap.
- Window embeddings are normalized, averaged per chunk, then re-normalized.
- Stored index files: embeddings.npy, embedding_ids.json, embedding_meta.json.

## Step 5 hybrid retrieval

- Candidate sets: BM25 top 20 and semantic top 20 within the selected course.
- Fusion method: Reciprocal Rank Fusion with k=60.
- Candidates are deduplicated by chunk_id and sorted by RRF score.
- Final result set: top 5 chunks.

## Step 6 grounded RAG

- Retrieval mode used for answering: hybrid RRF.
- LLM: OpenAI-compatible chat completions endpoint configured through .env.
- Active Groq model: openai/gpt-oss-20b.
- Fallback: extractive sentence selection with citations when no LLM is configured or the LLM call fails.
- Evidence gate: refuse when no results exist, or when hybrid search has no BM25 match and semantic similarity is below 0.30.
- Citation validation checks chunk membership, document ID, page number, exact quote presence, and inline citation markers.

## Step 7 API

- GET /api/health
- GET /api/courses
- GET /api/courses/{course_id}/documents
- POST /api/search
- POST /api/ask

## Step 8 frontend

- Framework: React with Vite.
- Screens: course selector, grounded-answer mode, search-only mode, citation chips, and retrieved-source panels.
- Vite development server proxies /api requests to http://127.0.0.1:8000.
- Frontend supports hybrid, BM25, and semantic search modes.

## Step 9 evaluation

- 40 questions: 20 SE101 and 20 HIST102.
- Questions are student-authored and marked pending lecturer review.
- Retrieval metrics: page-level Precision@5, Recall@5, MRR, and latency p50/p95.
- RAG metrics: correctness (0-2), citation accuracy (0/1), citation validity, refusal rate, and latency p50/p95.
- Saved results cover the two-course corpus and are documented with their rate-limit limitation.

## Remaining limitations

- The question set still needs lecturer or advisor review.
- The saved RAG run was dominated by extractive fallback because of provider HTTP 429 responses.
- Additional courses and larger evaluation sets remain future work.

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

## Technical decisions

- Chunk size: 650 tokens
- Chunk overlap: 120 tokens
- Top-k: 5
- Embedding model: sentence-transformers/all-MiniLM-L6-v2
- Retrieval modes: BM25, semantic, hybrid RRF
- LLM provider/model: [fill before Step 6]
- Evaluation unit: page

## Non-goals

Messaging, offline learning, mobile app, all-course support, complex authentication, analytics dashboards.

## Open questions

- Exact deadline and rubric
- Advisor/reviewer assignment
- Written approval for the two source documents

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

## Step 8 frontend

- Framework: React with Vite.
- Screens: course selector, grounded-answer mode, search-only mode, citation chips, and retrieved-source panels.
- Vite development server proxies /api requests to http://127.0.0.1:8000.
- Frontend supports hybrid, BM25, and semantic search modes.

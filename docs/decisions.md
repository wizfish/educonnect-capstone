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

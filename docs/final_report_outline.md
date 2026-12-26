# EduConnect Final Report Outline

## 1. Title page

Project title, student name, university, department, advisor, and submission date.

## 2. Abstract

Summarize the problem, the two-course scope, the hybrid retrieval and RAG method, the evaluation design, and the main findings.

## 3. Introduction

- Students spend too much time searching large course PDFs.
- General-purpose chatbots are not restricted to the selected course materials.
- EduConnect answers course-specific questions with evidence and citations.
- Scope: `SE101` and `HIST102` only.
- Non-goals: messaging, offline learning, all-course support, and complex authentication.

## 4. Problem statement and objectives

State the retrieval problem, the grounding problem, and the evaluation problem. List measurable objectives for precision, recall, MRR, answer correctness, citation accuracy, and response time.

## 5. Related work and background

Briefly explain:

- Keyword retrieval with BM25.
- Semantic retrieval with sentence embeddings.
- Reciprocal Rank Fusion.
- Retrieval-Augmented Generation.
- Citation validation and evidence gating.

## 6. Methodology

### Corpus and preprocessing

- PDF parsing with PyMuPDF.
- 650-word chunks with 120-word overlap and page preservation.
- 2 documents and 912 chunks total.

### Retrieval

- SQLite storage and course-scoped indexes.
- BM25 candidate set: top 20.
- Semantic model: `sentence-transformers/all-MiniLM-L6-v2`.
- Candidate set: top 20.
- Hybrid fusion: RRF with `k = 60`, final top 5.

### Grounded answering

- Groq OpenAI-compatible endpoint.
- Model: `openai/gpt-oss-20b`.
- Grounded JSON response and extractive fallback.
- Citation validation by chunk, document, page, exact quote, and inline marker.
- Evidence gate for weak retrieval.

### Evaluation design

- 40 student-authored questions: 20 per course.
- Gold answer and evidence page for each question.
- Comparisons: BM25, semantic, hybrid.
- Retrieval metrics: Precision@5, Recall@5, MRR, latency p50/p95.
- RAG metrics: correctness, citation accuracy, citation validity, refusal rate, and latency.
- State clearly that the question set still requires lecturer review.

## 7. Implementation

- Backend modules and FastAPI endpoints.
- SQLite schema and query logging.
- React and Vite frontend screens.
- Environment configuration and run commands.

## 8. Results

Include the tables and figures generated from:

- `evaluation/results/retrieval_summary.csv`
- `evaluation/results/rag_summary.csv`
- `evaluation/figures/`

Report exact numbers and do not round away important differences.

## 9. Discussion

- Hybrid improves Recall@5 and MRR over BM25 on the full question set.
- Semantic-only retrieval is weaker than hybrid on MRR in this small corpus.
- Hybrid latency is higher than BM25 but remains small in milliseconds.
- RAG response time is dominated by generation when the LLM succeeds.
- Citation validation separates quote/format validity from answer quality.

## 10. Limitations and threats to validity

- Only two courses and two source documents.
- Small 40-question student-authored evaluation set.
- Evidence page annotations need lecturer review.
- Single-page gold labels make Precision@5 naturally small.
- Provider rate limits caused 38 of 40 saved answers to use extractive fallback.
- Manual scores are rubric-based and should be spot-checked.

## 11. Conclusion and future work

Summarize the implemented system and measured retrieval improvement. Future work: more courses, lecturer-reviewed questions, multiple annotators, reranking, larger LLM rate limits, authentication, and deployment.

## 12. References and appendices

Include source materials, evaluation files, API examples, and screenshots.

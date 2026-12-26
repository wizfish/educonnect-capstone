# EduConnect Step 9 Evaluation

## Files

- `questions.csv`: 40 draft questions (20 SE101 and 20 HIST102), each with a gold answer, source document, and gold page(s).
- `evaluate_retrieval.py`: compares BM25, semantic, and hybrid RRF retrieval at top-k = 5.
- `evaluate_rrf_ablation.py`: evaluates hybrid retrieval sensitivity to RRF k values from 1 to 200.
- `evaluate_rag.py`: calls the running `/api/ask` endpoint, stores answers/citations/latency, and creates a summary.
- `results/`: created automatically by the scripts.

## Important review status

The questions are student-authored from the two selected course documents (formal source approval is pending) and are marked `student-authored; lecturer review pending`. Do not describe them as lecturer-reviewed unless a lecturer or advisor has actually reviewed them.

## Retrieval metrics (page-level)

- The evidence unit is one `(doc_id, page)` pair.
- Multiple chunks from the same page count once for precision and MRR.
- `Precision@5 = relevant unique pages retrieved in the top-5 chunks / 5`.
- `Recall@5 = relevant gold pages retrieved in the top-5 chunks / total gold pages for the question`.
- `MRR = 1 / rank of the first relevant page`, where page order follows the first retrieved chunk from that page; if no gold page appears in the top 5, MRR is 0.
- Latency is wall-clock query time in milliseconds, measured after one warm-up query per course and mode.

## RAG and citation scoring

- Automatic fields: refusal rate, citation validation pass rate, citation/gold-page hit rate, citation count, and latency p50/p95.
- Manual fields in `rag_results.csv`:
  - `answer_correctness_manual`: 0 = incorrect/unsupported, 1 = partially correct, 2 = fully correct and grounded.
  - `citation_accuracy_manual`: 1 = cited passage(s) support the claim, 0 = citation does not support the claim.
- Automatic citation validation proves that a quote exists in a retrieved source. It does not prove that the answer is factually complete or that a citation fully supports the answer; fill the manual columns after reading each answer and its cited source.

## Commands

Run retrieval evaluation from the project root:

```powershell
Set-Location 'C:\Users\HP\OneDrive\Desktop\educonnect'
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = '.\backend'
python .\evaluation\evaluate_retrieval.py
```

Run the RRF sensitivity analysis:

```powershell
python .\evaluation\evaluate_rrf_ablation.py
```

Run RAG evaluation while the backend is running in another terminal:

```powershell
python .\evaluation\evaluate_rag.py
```

For a short smoke test:

```powershell
python .\evaluation\evaluate_retrieval.py --limit 4
python .\evaluation\evaluate_rag.py --limit 2
```

After manually filling the two manual columns in `rag_results.csv`, recompute the summary without calling the API again:

```powershell
python .\evaluation\evaluate_rag.py --resume
```

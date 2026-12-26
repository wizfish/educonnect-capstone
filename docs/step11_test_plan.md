# Step 11 Test and Demo Plan

## Goal

Confirm that EduConnect survives repeated use, returns correct course-scoped results, handles weak-evidence behavior transparently, and can be demonstrated without live debugging.

## Test matrix

| Layer | Checks | Pass condition |
|---|---|---|
| Corpus | 2 documents, 912 chunks, page metadata | Counts match `documents` and `chunks` tables |
| Retrieval | BM25, semantic, hybrid; course isolation; duplicate check | Valid top-5 results only from the selected course |
| RAG | Grounded answer, citations, fallback, refusal gate | Answer is non-empty; citations and sources are returned; fake citations are rejected; out-of-scope refusal remains a known limitation |
| API | Health, courses, documents, search, ask, invalid inputs | Expected 200, 404, and 422 responses |
| Frontend | Load, ask, search, citations, sources, loading, error states | No blank state and no build errors |
| Security | `.env` ignored; no key in frontend or Git history | Secret scan passes |
| Reproducibility | README commands and build | Backend starts and frontend build succeeds |

## Automated smoke test

Start the backend first, then run:

```powershell
Set-Location 'C:\Users\HP\OneDrive\Desktop\educonnect'
.\.venv\Scripts\Activate.ps1
python .\evaluation\smoke_test_api.py
```

The report is written to `evaluation/results/smoke_test_report.txt`.

## Manual frontend test

1. Open `http://localhost:5173`.
2. Ask: `What is black-box testing and what does it validate?` on SE101.
3. Verify the answer, inline citations, and source cards.
4. Run hybrid and BM25 search for the same query and compare results.
5. Ask: `Describe the Gadaa system's period and generation cycle.` on HIST102.
6. Verify the answer cites page 84.
7. Explain that out-of-scope refusal is not yet reliable in extractive-only mode; do not present non-refusal as a passing refusal test.

## Bug priority

- P0: crash, wrong course data, fake citation, inability to start, or data loss. Fix immediately.
- P1: wrong page metadata, frequent citation failures, broken main flow, or README gaps. Fix before submission.
- P2: cosmetic polish, extra formats, authentication, deployment, or advanced analytics. Record as future work.

## Seven-minute demo script

1. 0:00-0:40: Problem and why course-scoped grounding matters.
2. 0:40-1:20: Architecture: ingestion, BM25, embeddings, RRF, RAG, citation validation.
3. 1:20-2:10: Show course selection and indexed document counts.
4. 2:10-3:20: Compare BM25 and hybrid retrieval for one SE101 question.
5. 3:20-5:00: Show a cited answer, open one source, and mention the citation and refusal-gate limitations.
6. 5:00-6:10: Show retrieval and RAG metrics, including one limitation.
7. 6:10-7:00: Contribution, limitations, and future work.

## Backup plan

- Record a short screen video of the working demo before presentation day.
- Keep the project on the presentation laptop and a second backup drive.
- Do not debug live for more than 30 seconds; switch to the recorded demo if needed.

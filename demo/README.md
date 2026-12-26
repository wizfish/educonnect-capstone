# EduConnect Demo Guide

## Startup

Terminal 1 - backend:

```powershell
Set-Location C:\Users\HP\OneDrive\Desktop\educonnect
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = .\backend
python -m uvicorn app.main:app --app-dir backend --port 8000
```

Terminal 2 - frontend:

```powershell
Set-Location C:\Users\HP\OneDrive\Desktop\educonnect\frontend
npm run dev
```

Open `http://localhost:5173/` after both services start.

Terminal 2 - API smoke check, while the backend is running:

```powershell
Set-Location C:\Users\HP\OneDrive\Desktop\educonnect
.\.venv\Scripts\Activate.ps1
python .\evaluation\smoke_test_api.py
```

Expected result: 11/11 checks pass and the report is written to
`evaluation/results/smoke_test_report.txt`.

## Suggested live flow (3-5 minutes)

1. Show the course selector and explain course isolation.
2. Point out the `Source review: pending lecturer approval` badge.
3. Select `SE101 - Software Engineering`.
4. Ask: `What is project velocity in Extreme Programming?`
5. Show the answer, citation `[A01 p. 80]`, source preview, and timing.
6. Switch to search comparison mode and compare BM25, semantic, and hybrid RRF.
7. Select `HIST102` and show that retrieval remains course-scoped.
8. Show `GET /api/health` or mention the 11/11 smoke-test result.

## Verified example to discuss

Question ID: `SE101-Q04`

- Gold page: 80
- Manual correctness: 2/2
- Citations valid: true
- Main limitation: the extracted PDF passage begins with noisy figure/header text.

## Failure example to discuss honestly

Question ID: `SE101-Q09`

- Gold page: 214
- Returned citations: pages 229 and 197
- Manual correctness: 0/2
- Lesson: citation format can be valid while the selected evidence is wrong.

## Required disclosures

- The source manifest marks both PDFs as `approved_by=pending`.
- The 40 questions are student-authored and pending lecturer review.
- Manual correctness and citation scores are single-review, assistant-assisted rubric judgments.
- The saved RAG run contains 38 extractive-fallback answers and only 2 LLM answers because Groq returned HTTP 429 rate limits.
- The prototype is local, has no production authentication, and has not been load-tested.
- Out-of-scope refusal is not yet reliable in extractive-only mode: three exploratory prompts returned irrelevant passages because zero-score BM25 candidates passed the gate. Do not demonstrate an unanswerable question as a guaranteed refusal.

## RRF sensitivity takeaway

The ablation over `k = 1, 5, 10, 30, 60, 100, 200` found that Precision@5 and Recall@5 were unchanged. MRR was lower only at `k = 1` (`0.7092`) and `k = 5` (`0.7146`), then remained `0.7229` from `k = 10` onward. The default `k = 60` is on this stable plateau; latency variation was non-monotonic and treated as measurement noise.

## Optional recording checklist

- [ ] Use 1280x720 or 1920x1080 screen recording.
- [ ] Keep the recording between 3 and 5 minutes.
- [ ] Show backend and frontend startup without exposing `.env` or API keys.
- [ ] Use the verified live flow above.
- [ ] Add the recording as `demo/EduConnect_Demo.mp4` if required.

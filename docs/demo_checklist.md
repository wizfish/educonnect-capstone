# EduConnect Final Demo Checklist

## Start commands

Backend terminal:

```powershell
Set-Location 'C:\Users\HP\OneDrive\Desktop\educonnect'
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH = '.\backend'
python -m uvicorn app.main:app --app-dir backend --port 8000
```

Frontend terminal:

```powershell
Set-Location 'C:\Users\HP\OneDrive\Desktop\educonnect\frontend'
npm run dev
```

Open `http://localhost:5173`.

## Pre-demo checks

- `GET /api/health` returns `SE101` and `HIST102`.
- Both courses appear in the course selector.
- Document lists show source metadata and the pending lecturer-approval status.
- `npm run build` succeeds without errors.
- Backend startup loads the embedding model and completes startup.
- Do not expose `.env` or the API key during the demo or screenshots.

## Recommended live demo flow

1. Select `SE101`.
2. Ask: `What is black-box testing and what does it validate?`
3. Confirm that the answer is grounded, inline citations appear, and source cards are shown.
4. Switch to search-only mode and compare `hybrid` with `bm25`.
5. Confirm that hybrid returns relevant passages with RRF, BM25, and semantic ranks.
6. Select `HIST102`.
7. Ask: `Describe the Gadaa system's period and generation cycle.`
8. Confirm that the answer cites the history document and page 84.
9. Do not present an unanswerable question as a guaranteed refusal: exploratory extractive-only checks returned irrelevant passages for out-of-scope prompts. Explain this calibrated-gate limitation if asked.

## Useful test questions

SE101:

- `What are the three golden rules of user-interface design?`
- `What is integration testing?`
- `How is overall risk exposure calculated?`

HIST102:

- `When and under which Aksumite king did Christianity become the state religion?`
- `Why did the Christian kingdom and Ifat rival each other over Zeila?`
- `When did the Oromo population movement occur?`

## Final validation commands

```powershell
Set-Location 'C:\Users\HP\OneDrive\Desktop\educonnect'
.\.venv\Scripts\Activate.ps1
python -m compileall backend\app
Set-Location .\frontend
npm run build
Set-Location ..
git status
```

## Evidence to capture

- Screenshot of grounded SE101 answer with citations.
- Screenshot of HIST102 hybrid search results.
- Screenshot of retrieval summary table or chart.
- Screenshot of RAG summary table or chart.
- Screenshot of passing frontend build.

# EduConnect Deployment

EduConnect is configured to deploy as one Docker web service. FastAPI serves both
the `/api` endpoints and the built React interface, so the browser uses
same-origin `/api` requests.

## What is included

- `Dockerfile` builds the React frontend and runs FastAPI with Uvicorn.
- `backend/requirements-deploy.txt` installs only runtime dependencies.
- `render.yaml` describes a Render Docker web service.
- `.gitignore` now allows the four runtime index files under `data/indexes/`.
- `.dockerignore` excludes local environments, raw PDFs, reports, and secrets.

## Required environment variables

Set these in the hosting dashboard. Never commit them.

- `LLM_BASE_URL=https://api.groq.com/openai/v1`
- `LLM_API_KEY=<your provider key>`
- `LLM_MODEL=openai/gpt-oss-20b`
- `CORS_ORIGINS` is optional because the frontend is served from the same origin.

## Commit and push

After copying the deployment files into the main project, commit the index files,
the updated backend, `.gitignore`, and the deployment files:

```powershell
git add .gitignore Dockerfile .dockerignore render.yaml DEPLOYMENT.md backend/app/main.py backend/requirements-deploy.txt data/indexes/educonnect.db data/indexes/embeddings.npy data/indexes/embedding_ids.json data/indexes/embedding_meta.json
git commit -m "Add single-service Docker deployment"
git push
```

## Render deployment

1. Create a Render account at `https://render.com`.
2. Choose **New +** and then **Blueprint**.
3. Connect the GitHub repository `wizfish/educonnect-capstone`.
4. Render detects `render.yaml` and creates the `educonnect` Docker service.
5. Enter `LLM_API_KEY` when prompted. Confirm the base URL and model values.
6. Deploy and wait for `/api/health` to return `200 OK`.
7. Open the Render URL and test both `SE101` and `HIST102`.

The image installs CPU PyTorch and the sentence-transformer model, so the first
build can take several minutes. Use a plan with at least 1 GB RAM; a 512 MB
instance may run out of memory while loading PyTorch.

## Post-deploy checks

- `GET /api/health` lists `HIST102` and `SE101`.
- `GET /api/courses` returns both courses.
- A grounded `SE101` answer includes citations and source cards.
- `HIST102` search remains course-scoped.
- The interface loads at the service root URL.

If an LLM request is rate-limited or the key is unavailable, the application
uses its documented extractive fallback.

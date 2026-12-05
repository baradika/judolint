# JUDOLINT Backend

OSINT backend for discovering, scraping, and analyzing websites that look tied to
online gambling in Indonesia. It exposes a REST API for the frontend and runs
persistent background jobs for discovery, scraping, evidence storage, human
review, and exporting a submission-ready list of URLs.

## What it does

- Discovery through the Tavily Search API and a configurable SearXNG instance.
- Deterministic query generation from Indonesian and English keywords. No AI tokens used.
- Competition-aware URL normalization and deduplication.
- Static scraping with httpx and BeautifulSoup4, guarded by SSRF checks.
- JavaScript rendering through Obscura over CDP and Playwright.
- Rule-based gambling indicator extraction.
- DeepSeek classification via Token Harbor, with dynamic free model selection and caching.
- Persistent jobs: start, pause, resume, cancel, retry.
- Human review to approve or reject candidates.
- Submission export as TXT, CSV, and evidence dossiers.

## Quick start

Fastest path, no manual Python setup:

```bash
./run.sh
```

That creates `.env` if missing, builds the image, starts the backend on
`http://127.0.0.1:8000`, and waits until it is up. This is a single monorepo:
the backend lives at the root, the frontend goes in `frontend/`.

Other modes:

```bash
./run.sh full     # backend + SearXNG + Obscura
./run.sh logs     # follow backend logs
./run.sh down     # stop everything
```

Without Docker (Python 3.11+):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env
.venv/bin/python -m scripts.init_db
.venv/bin/uvicorn judolint.main:app --host 127.0.0.1 --port 8000
```

Swagger UI is at `http://127.0.0.1:8000/docs`, health check at
`http://127.0.0.1:8000/health`.

The backend runs without external credentials. Discovery reports providers as
unavailable, scraping and export still work with synthetic data, and
classification falls back to the deterministic rules.

## Tests

```bash
.venv/bin/python -m pytest -q            # unit, live tests excluded
.venv/bin/python -m pytest -m live -q    # real integrations, needs .env
```

## Docs

- `docs/BACKEND_AUDIT.md` - initial workspace audit.
- `docs/LOCAL_SETUP.md` - install and run.
- `docs/TESTING_GUIDE.md` - manual workflow and failure cases.
- `docs/FRONTEND_INTEGRATION.md` - API contract and frontend examples.
- `docs/FRONTEND_GUIDE.md` - working guide for the frontend agent.
- `docs/API_REFERENCE.md` - endpoint and schema summary.
- `IMPLEMENTATION_REPORT.md` - final implementation report.

## Limits

- DeepSeek is only called on free models listed by the Token Harbor allowance.
- No automatic fallback to paid models.
- No automatic submission to the IMPHNEN dashboard.
- Global cross-team duplicates cannot be detected from this backend.

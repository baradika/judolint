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

Without Docker (Python 3.11+), and to pick a different port, change the
`--port` value:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env
.venv/bin/python -m scripts.init_db
.venv/bin/uvicorn judolint.main:app --host 127.0.0.1 --port 8000
```

For Docker, set `APP_PORT` in `.env` (for example `APP_PORT=9000`) and run
`./run.sh` again. The container still listens on 8000 internally; `APP_PORT` is
the host port.

Swagger UI is at `http://127.0.0.1:8000/docs`, health check at
`http://127.0.0.1:8000/health`.

The backend runs without external credentials. Discovery reports providers as
unavailable, scraping and export still work with synthetic data, and
classification falls back to the deterministic rules.

## Run the discovery flow (terminal)

Start the stack first, then run this flow. It needs `curl`. If `API_AUTH_TOKEN`
is set, add `-H "Authorization: Bearer <token>"` to every POST below.

```bash
# 1. start the stack
./run.sh full

# 2. start a discovery job and capture its id
JOB=$(curl -s -X POST http://127.0.0.1:8000/api/v1/discovery/start \
  -H 'content-type: application/json' \
  -d '{"providers":["tavily","searxng"],"categories":["curated","slang","transaction","direct"],"query_limit":20,"max_results":5,"scrape":true,"analyze":true,"render":true,"process_pending":true,"expand_subdomains":true}' \
  | grep -o '"id":"[^"]*"' | head -1 | cut -d'"' -f4)

# 3. poll until state is COMPLETED (or FAILED)
curl -s http://127.0.0.1:8000/api/v1/jobs/$JOB

# 4. list candidates that look like gambling
curl -s "http://127.0.0.1:8000/api/v1/candidates?classification=HIGH_CONFIDENCE_GAMBLING&limit=50"
curl -s "http://127.0.0.1:8000/api/v1/candidates?classification=PROBABLE_GAMBLING&limit=50"
curl -s "http://127.0.0.1:8000/api/v1/candidates?classification=AFFILIATE_OR_PROMOTION&limit=50"

# 5. inspect one candidate with its evidence
curl -s http://127.0.0.1:8000/api/v1/candidates/45

# 6. approve a candidate
curl -s -X POST http://127.0.0.1:8000/api/v1/candidates/45/review \
  -H 'content-type: application/json' \
  -d '{"decision":"APPROVED","reviewer":"you","notes":"clear evidence"}'

# 7. export the approved URLs
curl -s -X POST http://127.0.0.1:8000/api/v1/exports/generate
cat output/submission_ready.txt
```

Notes:

- `process_pending` also analyzes candidates that were discovered earlier but
  never scraped, so previous results are picked up.
- `expand_subdomains` enumerates subdomains of discovered domains from
  Certificate Transparency logs and adds them as candidates. Different subdomains
  count as different competition entries.
- The job runs in the background. Poll `/api/v1/jobs/$JOB` until `state` becomes
  `COMPLETED`, `FAILED`, or `CANCELLED`.
- The free AI tier is rate limited, so large runs are slow. Prefer a few small
  batches over one huge run.
- Only candidates you `APPROVED` end up in `submission_ready.txt`.
- To start over, run `./run.sh down`, delete `data/judolint.db`, then `./run.sh`.

## Submission package (Hackathon 303)

The competition submission is one seed domain plus `claims.json` and a text
dossier PDF, not a URL list. After a candidate is reviewed and approved:

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/candidates/<id>/package \
  -H 'content-type: application/json' \
  -d '{"contact":"you@example.com","team":"Your Team","category_claim":"judol"}'
```

Files land in `output/packages/<seed_domain>/` as `claims.json` and `dossier.pdf`
(with a text layer). Generate for every approved candidate at once:

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/exports/packages
```

Item codes follow the official list in `CONTEXT.md`. Subdomains of the same
registered domain only earn confirmation credit, so prefer distinct registered
domains.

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

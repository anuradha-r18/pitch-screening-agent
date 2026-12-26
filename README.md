# PitchScreen — AI-Powered Investor Pitch Screening Platform

PitchScreen sits between founders and investors. Founders submit a pitch. An AI agent validates it, interviews the founder, fact-checks their claims on the web, compares the pitch with similar historical pitches, and scores it against a transparent rubric. Only pitches at or above the qualification threshold (default **7/10**) reach matched investors. Investors respond within a 24-hour window, and they can accept, decline or book a video meeting.

```
pitch-screening-agent/
├── backend/                 FastAPI + SQLAlchemy + Postgres/pgvector + Gemini   (new modular backend)
│   ├── app/
│   │   ├── main.py          app factory, CORS, error handling, health
│   │   ├── core/            config (env vars), JWT/bcrypt security, rate limiting, logging
│   │   ├── db/              engine/session, pgvector column type
│   │   ├── models/          20 tables (users, pitches, questions, answers, findings, reports, matches, meetings, emails, jobs, audit…)
│   │   ├── api/routes/      auth · pitches · interview · investors · meetings · admin · legacy
│   │   ├── services/
│   │   │   ├── ai/client.py     Gemini wrapper: JSON output, retries/backoff on 429/503, concurrency cap, prompt-injection guard
│   │   │   ├── extraction.py    PDF / PPTX / DOCX / TXT extraction + upload validation & storage
│   │   │   ├── analysis.py      spam/gibberish validation + 13-section structured analysis
│   │   │   ├── interview.py     contextual questions, answer assessment, follow-ups, contradiction detection
│   │   │   ├── research.py      Tavily web search + claim verification (only real, cited sources)
│   │   │   ├── similarity.py    embeddings, similarity scoring 0–100, comparative analysis, RAG calibration
│   │   │   ├── scoring.py       9-criteria weighted score (weights computed in code)
│   │   │   ├── matching.py      investor matching (sector, stage, check size, thesis embedding)
│   │   │   ├── meetings.py      Jitsi / Google Meet links + .ics invites
│   │   │   ├── email/           Resend / SMTP / console providers, templates, idempotent logging
│   │   │   └── pipeline.py      background jobs + 24h timeout sweep
│   │   ├── worker/          durable Postgres job queue (SKIP LOCKED) + scheduler
│   │   └── cli.py           create-admin, seed-demo-investors
│   ├── alembic/             database migrations
│   └── tests/               unit tests + live end-to-end workflow test
├── pitch-frontend/          React 19 + Tailwind + React Router (founder, investor & admin portals)
├── legacy_prototype/        original prototype scripts, kept for reference
├── docker-compose.yml       production-style stack (db, api, worker, frontend)
└── .env                     API keys (read by the backend)
```

## Architecture

```
React SPA ──HTTPS/JWT──► FastAPI (stateless, N replicas)
                           │  writes pitch + enqueues job
                           ▼
                    PostgreSQL + pgvector  ◄──── Worker processes (N)  ──► Gemini (analysis, interview, scoring, embeddings)
                    (data, vectors, jobs,          │  SKIP LOCKED queue        ──► Tavily (web research)
                     emails, audit log)            │  scheduler: 24h timeouts  ──► Resend/SMTP (email)
                                                   │                           ──► Jitsi / Google Calendar (meetings)
```

**Why it's built this way (and how it scales to roughly 500–1,000 customers):**
* **AI work never runs inside an HTTP request.** One evaluation takes 6–10 LLM calls and can take minutes when Gemini is busy. Requests only write to the DB and enqueue a job, so the API stays fast under load.
* **One datastore.** Postgres holds relational data, pgvector embeddings (HNSW index), the job queue, email logs and the audit trail. There's no Redis or Celery to run. Supabase works as-is.
* **Horizontal scaling.** API replicas are stateless (JWT). Worker processes claim jobs with `FOR UPDATE SKIP LOCKED`, so you can add workers for more AI throughput. Jobs survive restarts and retry with backoff.
* **Quota protection.** There's a per-process AI concurrency cap and exponential backoff on 429/503 responses. Failed jobs mark the pitch "processing error" with a Retry button, and never crash.
* **Exactly-once notifications.** The 24h timeout uses an atomic compare-and-set on the match status plus a unique `dedupe_key` on email logs. An investor response cancels the timeout automatically.

Rough capacity: with Gemini paid-tier quotas, 2 workers × 2 threads process about 40–60 evaluations per hour. Scale it with `docker compose up --scale worker=N` and `AI_MAX_CONCURRENCY`.

## Workflow

1. **Sign up** as a founder or investor (JWT auth, role-based access).
2. **Founder submits** startup details and a deck (PDF/PPTX/DOCX/TXT, up to 3 files) and/or a written pitch.
3. **Validation**: heuristics plus AI reject spam, gibberish, empty and irrelevant documents. Missing information is never grounds for rejection.
4. **Analysis**: all 13 sections (problem … growth strategy) are rated covered/partial/missing, with key claims and an anonymised summary.
5. **Similarity**: the pitch is embedded and compared with historical pitches (pgvector). Comparisons are scored on 8 facets and banded low/moderate/high/very high. High similarity triggers differentiation questions.
6. **AI interview**: contextual questions in a chat UI. Each answer is assessed (sufficient/unclear/evasive/contradictory) against the pitch and earlier answers, with one follow-up where needed.
7. **Research**: claims are web-searched (Tavily) and judged verified / partially supported / unsupported / contradicted / unverifiable. Only real search-result URLs can be cited. Competitors are researched too.
8. **Scoring**: 9 weighted criteria (15/15/15/10/15/10/10/5/5), each with reasoning and an evidence status. The overall score is computed in code. Similar evaluated pitches (with consent) are retrieved as calibration examples (RAG).
9. **Qualification**: if score ≥ threshold the pitch is **Qualified**: it gets matched to investors, forwarded by email, and a 24h timer starts. Otherwise it's marked **Needs Improvement**, with a detailed report and resubmission (versioned).
10. **Investor** reviews the summary, report, sources, founder answers, deck and similar ideas, then accepts, declines or schedules a meeting (video link + .ics emailed to both sides).
11. **No response in 24h**: the match is set to **No Response**, the founder is emailed once ("not a rejection"), and they can submit to other investors.

## Running locally

Prerequisites: Python 3.11+, Node 18+, Docker (for Postgres + pgvector).

```bash
# 1. Database (Postgres 16 + pgvector on port 5433)
docker run -d --name pitchscreen-db -e POSTGRES_USER=pitch -e POSTGRES_PASSWORD=pitch_dev_pw \
  -e POSTGRES_DB=pitchscreen -p 5433:5432 -v pitchscreen_pgdata:/var/lib/postgresql/data pgvector/pgvector:pg16
```

```bash
# 2. Backend
cd backend
python -m venv ../venv && ../venv/bin/pip install -r requirements.txt   # (venv already exists in this repo)
cp .env.example .env            # then set SECRET_KEY; API keys can stay in ../.env
../venv/bin/alembic upgrade head
../venv/bin/python -m app.cli create-admin --email you@yourco.com --name "Admin"
../venv/bin/python -m app.cli seed-demo-investors --password 'choose-a-demo-password'   # optional, for demos
../venv/bin/uvicorn app.main:app --reload --port 8000
```

```bash
# 3. Frontend
cd pitch-frontend
npm install
npm start          # http://localhost:3000  (API URL from .env: REACT_APP_API_URL)
```

API docs: http://localhost:8000/docs

With `EMBEDDED_WORKER=true` (the dev default), the API process also runs the job worker and scheduler. In production set it to `false` and run `python -m app.worker` separately (`docker compose up --build` does this for you).

### Tests

```bash
cd backend
../venv/bin/python -m pytest tests/test_units.py -q          # fast, offline
DEMO_INVESTOR_PASSWORD=... ADMIN_PASSWORD=... ../venv/bin/python tests/e2e_flow.py   # live API, real AI calls (~10 min)
```

## Configuration (environment variables)

| Variable | Required | Purpose |
|---|---|---|
| `GOOGLE_API_KEY` | **yes** | Gemini (analysis, interview, scoring, embeddings) |
| `DATABASE_URL` | **yes** | Postgres 14+ with `pgvector` (local Docker or Supabase) |
| `SECRET_KEY` | **yes (prod)** | JWT signing key (32+ random chars) |
| `TAVILY_API_KEY` | recommended | Web research. Without it, claims are marked "cannot be verified" (never "verified") |
| `RESEND_API_KEY` + `SENDER_EMAIL` | for email | Email delivery. The sender's domain must be verified in Resend to email arbitrary recipients |
| `SMTP_HOST/PORT/USER/PASSWORD` | alternative | SMTP email instead of Resend |
| `EMAIL_PROVIDER` | | `auto` (resend → smtp → console), or force one. `console` only logs |
| `MEETING_PROVIDER` | | `jitsi` (default, no setup) or `google` |
| `GOOGLE_SERVICE_ACCOUNT_FILE`, `GOOGLE_CALENDAR_IMPERSONATE` | for Google Meet | Service account with domain-wide delegation on a Google Workspace domain |
| `QUALIFICATION_THRESHOLD`, `INVESTOR_RESPONSE_HOURS`, `MATCH_TOP_N` | | Defaults 7.0 / 24 / 3. Admins can also change these at runtime in the UI |
| `SIMILARITY_BANDS`, `SIMILARITY_COS_FLOOR/CEIL` | | Similarity calibration |
| `FRONTEND_URL`, `CORS_ORIGINS` | | Links in emails, allowed browser origins |

## Security & privacy

* bcrypt password hashing, JWT bearer auth, role-based access (founder / investor / admin), rate limits on auth, submissions and interviews.
* Founders can only access their own pitches. Investors can only open pitches forwarded to them. Decks are served only through authorised endpoints (never public URLs). Downloads are audit-logged.
* Founder content is wrapped as untrusted data in every prompt (prompt-injection guard). User content in emails is HTML-escaped.
* Similarity comparisons use **anonymised summaries only**. Founders never see other founders' pitches. Investors see anonymised comparisons plus outcomes only.
* A pitch is used as a RAG calibration example only if the founder opted in (`consent_to_learning`). The model is **not** retrained on submissions.
* Audit log of logins, submissions, forwards, decisions, meetings, downloads and settings changes.

## Continuous learning

The platform learns through a growing knowledge base, not by retraining the model:
* every valid pitch adds an anonymised embedding and facets to `pitch_embeddings` (pgvector, HNSW index)
* new pitches retrieve similar historical pitches → similarity detection, differentiation questions, comparative analysis
* scoring retrieves similar **evaluated, consented** pitches with their category scores and real investor outcomes as calibration examples
* investor decisions plus an optional "AI accuracy" rating (1–5) are stored in `investor_decisions`, giving a human-feedback dataset for future evaluation or fine-tuning (consented data only)

## API overview

| Area | Endpoints |
|---|---|
| Auth | `POST /api/auth/signup`, `POST /api/auth/login`, `GET/PATCH /api/auth/me` |
| Founder | `GET /api/meta`, `POST /api/pitches` (multipart), `GET /api/pitches`, `GET /api/pitches/{id}`, `POST /api/pitches/{id}/resubmit`, `/retry`, `/rematch`, `GET /api/pitches/{id}/documents/{doc}` |
| Interview | `GET /api/pitches/{id}/interview`, `POST …/interview/answer`, `…/skip`, `…/complete` |
| Investor | `GET/PUT /api/investor/profile`, `GET /api/investor/pitches`, `GET /api/investor/stats`, `GET /api/investor/pitches/{id}`, `POST …/decision`, `POST …/meeting` |
| Meetings | `GET /api/meetings`, `POST /api/meetings/{id}/cancel` |
| Admin | `GET/PUT /api/admin/settings`, `GET /api/admin/stats`, `POST /api/admin/run-timeouts` |
| Legacy (prototype-compatible) | `POST /validate`, `/questions`, `/check-answers`, `/upload-pitch` |
| Ops | `GET /health`, `GET /docs` |

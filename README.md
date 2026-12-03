# Autonomous AI Research Agent

A production-oriented **multi-agent autonomous research platform** built with **FastAPI**, **LangGraph**, **Google Gemini**, **Tavily Web Search**, **PostgreSQL**, **ReportLab PDF Generation**, and a **React.js + Tailwind CSS + shadcn/ui** dashboard.

Accepts natural-language research objectives, decomposes sub-tasks, collects and deduplicates web sources, synthesizes structured findings, verifies claims against primary evidence with conflict detection, compiles academic-style PDF reports with Matplotlib charts, and enforces a mandatory **Human-in-the-Loop approval gate** before completion.

---

## Architecture

```mermaid
flowchart LR
    UI["React Dashboard (Vite + Tailwind)"] -->|"REST JSON + Blob PDF (/api/v1)"| API["FastAPI Backend"]
    API -->|"Dispatch + Checkpoint"| LG["LangGraph Multi-Agent Workflow"]
    LG --> P["Planner Agent"] --> R["Web Research Agent (Tavily)"] --> A["Analysis Agent (Gemini)"] --> V["Verification & Citation Engine"] --> S{"Supervisor Quality Gate"}
    S -->|"Gaps & budget remain"| R
    S -->|"Quality threshold met"| RP["PDF Report Agent (ReportLab)"]
    RP -->|"status = awaiting_approval"| HR["Human Review Gate (Approve / Revise / Reject)"]
    API <--> DB[("PostgreSQL + Alembic")]
    RP --> FS[("Report Storage (/app/storage/reports)")]
```

---

## Key Features

- **LangGraph Multi-Agent Orchestration:** Stateful `Planner → Research → Analysis → Verification → Supervisor → Report` graph with bounded iterations and `AsyncPostgresSaver` checkpoint persistence.
- **Evidence Verification & Conflict Audit:** Extracts atomic factual claims, cross-checks supporting vs. contradicting evidence, evaluates domain/source credibility & duplicates, and builds traceable numbered citations (`[1]`, `[2]`).
- **Professional PDF Reports:** Automated multi-section academic PDF reports with dynamic Matplotlib charts, verification coverage summaries, versioning, and sanitized `Content-Disposition` downloads.
- **Human-in-the-Loop Governance:** Sessions pause at `awaiting_approval` until a reviewer approves (`completed`), requests revision with feedback (`planning` + `revision_requested`), or rejects with reason (`cancelled` + `rejected`). Duplicate and invalid transitions return HTTP `409 Conflict`.
- **Security Hardening:** Public-URL-only validation blocking SSRF (`localhost`, `169.254.169.254`, private RFC1918 IPs), path-traversal guards on PDF downloads, structured JSON log secret redaction, sliding-window HTTP `429` rate limiting, strict non-wildcard CORS, and security headers (`nosniff`, `DENY`, `no-store`).

---

## Technology Stack

- **Backend:** Python 3.12+, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0 ORM, Alembic, PostgreSQL (`psycopg`), LangGraph, `google-genai`, `tavily-python`, ReportLab, Matplotlib, Pytest.
- **Frontend:** React 18 (JavaScript `.jsx` only), Vite, Tailwind CSS, Radix UI (`shadcn/ui`), Axios, Recharts, React Hook Form + Zod, Lucide React, Vitest + React Testing Library.
- **Containerization & Hosting:** Docker multi-stage images, Nginx SPA server, Docker Compose (`postgres` + `backend` + `frontend`), `vercel.json`, and `render.yaml`.

---

## Repository Structure

```text
.
├── backend/
│   ├── alembic/                  # Migration env and versioned DDL scripts
│   ├── alembic.ini
│   ├── app/
│   │   ├── agents/               # LangGraph state, supervisor, nodes, prompts, checkpointer
│   │   ├── api/routes/           # agent, analytics, health, llm, reports, research, reviews, sessions
│   │   ├── core/                 # config, logging, exceptions, rate_limit
│   │   ├── db/                   # SQLAlchemy Base, engine/session, ORM models
│   │   └── services/             # llm, research, verification, reporting, review, analytics
│   ├── tests/                    # 52 pytest tests across unit, API, security, and E2E integration
│   ├── .env.example
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── __tests__/            # Vitest + React Testing Library suites
│   │   ├── components/           # ui/, common/, layout/, dashboard/, research/, reports/
│   │   ├── constants/            # Status & stage mappings
│   │   ├── context/              # ThemeContext, ToastContext, AppContext
│   │   ├── hooks/                # Controlled polling hook
│   │   ├── pages/                # 10 application pages
│   │   ├── routes/               # AppRoutes.jsx
│   │   ├── services/             # Axios API client and domain service modules
│   │   └── utils/
│   ├── .env.example
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── vercel.json
├── docs/
│   └── API_INTEGRATION_MAPPING.md
├── docker-compose.yml
├── render.yaml
└── README.md
```

---

## Local Development Setup

### Prerequisites
- Python `3.12+`
- Node.js `20+` / npm `10+`
- PostgreSQL `15+`
- API keys for Google Gemini (`GEMINI_API_KEY`) and Tavily (`TAVILY_API_KEY`)

### 1. Database & Backend

```bash
cd backend
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit backend/.env with DATABASE_URL, GEMINI_API_KEY, and TAVILY_API_KEY
```

Run database migrations (safe forward-only upgrades; never auto-drops data):

```bash
alembic upgrade head
```

Start the FastAPI server:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Interactive OpenAPI docs are available at `http://localhost:8000/docs` when running in development.

### 2. Frontend

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173`.

---

## Environment Profiles

| Variable | Local Development | Automated Tests | Production |
|---|---|---|---|
| `APP_ENV` | `development` | `test` | `production` |
| `DEBUG` | `true` | `false` | `false` |
| `DATABASE_URL` | Local Postgres DSN | Temp SQLite test fixture | Managed PostgreSQL TLS DSN |
| `GEMINI_API_KEY` / `TAVILY_API_KEY` | Valid local keys | Mocked in test suite | Secret manager / host env vars |
| `RATE_LIMIT_ENABLED` | `true` | `false` (except dedicated 429 test) | `true` |
| `FRONTEND_URL` / `CORS_ORIGINS` | `http://localhost:5173` | Test defaults | Exact HTTPS Vercel/site domain |
| `VITE_API_BASE_URL` (Frontend) | `http://localhost:8000/api/v1` | Vitest mocked API client | `https://<backend-host>/api/v1` |

> Never put `GEMINI_API_KEY`, `TAVILY_API_KEY`, or `DATABASE_URL` in `frontend/.env`.

---

## Docker Compose Setup

Create a root `.env` (or export `GEMINI_API_KEY` and `TAVILY_API_KEY` in your shell) and run:

```bash
docker compose up --build
```

Services started:
- `postgres` (`postgres:16-alpine`) with persistent volume `postgres_data` and `pg_isready` health check.
- `backend` running `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000` with persistent `report_storage` volume.
- `frontend` (`nginx:1.27-alpine`) serving the static SPA build on port `5173`.

---

## Running Tests & Builds

### Backend (Pytest — 52 tests, no paid API keys needed)
```bash
cd backend
./venv/bin/pytest -v
```

### Frontend (Vitest + React Testing Library & Production Build)
```bash
cd frontend
npm test
npm run build
```

---

## Deployment Guide

### Backend on Render (`render.yaml`)
1. Connect this Git repository to Render as a Blueprint using `render.yaml`.
2. Provision the managed PostgreSQL database (`autonomous-research-db`) and attach the persistent disk mounted at `/app/storage/reports`.
3. Set secret environment variables in Render Dashboard: `GEMINI_API_KEY`, `TAVILY_API_KEY`, `FRONTEND_URL` (your Vercel URL), and `CORS_ORIGINS`.
4. Render executes `alembic upgrade head` via `preDeployCommand` and verifies `/api/v1/health`.

### Frontend on Vercel
1. Import the repository into Vercel and set **Root Directory** to `frontend`.
2. [vercel.json](file:///Users/aditya/Autonomous%20AI%20Research%20Agent/frontend/vercel.json) handles SPA client-side routing rewrites.
3. Configure `VITE_API_BASE_URL=https://<your-render-backend-domain>/api/v1` and redeploy.

---

## Known Limitations

- **Authentication & RBAC:** User authentication is not yet implemented. In `production` mode (`APP_ENV=production`), unauthenticated `/api/v1/agent/*`, `/api/v1/llm/test`, and `/api/v1/research/search|extract` endpoints are disabled/blocked until JWT/session auth middleware is integrated.
- **In-Process Background Worker:** Long-running LangGraph workflows execute as asyncio background tasks coordinated with `AsyncPostgresSaver` checkpoints; single-process deployments suit low-to-moderate concurrency, while multi-worker scaling requires moving graph execution onto a dedicated worker queue (e.g., Redis + ARQ/Celery).
- **Local Verification Caveat:** Docker CLI and a live local PostgreSQL server were not installed on the verification host machine; Docker configs were authored cleanly and backend database/migration/integration tests were verified using SQLite fixtures plus offline PostgreSQL Alembic DDL compilation.

See [API_INTEGRATION_MAPPING.md](file:///Users/aditya/Autonomous%20AI%20Research%20Agent/docs/API_INTEGRATION_MAPPING.md) for the full endpoint-to-UI mapping.

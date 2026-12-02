# Autonomous AI Research Agent — Backend

Backend API service for the **Autonomous AI Research Agent**, built with Python 3.12+, FastAPI, SQLAlchemy 2.0, PostgreSQL, Alembic, Google Gen AI (`google-genai`), Tavily (`tavily-python`), LangGraph, ReportLab, and Matplotlib.

## Folder Structure

```text
backend/
├── app/
│   ├── main.py                        # FastAPI app factory, lifespan, CORS, routers & error handlers
│   ├── agents/                        # LangGraph multi-agent orchestration
│   ├── api/routes/
│   │   ├── health.py                  # Liveness & PostgreSQL readiness endpoints
│   │   ├── agent.py                   # Start & monitor LangGraph autonomous research runs
│   │   ├── verification.py            # Verification summary, source evaluation & citations endpoints
│   │   ├── reports.py                 # Generate, inspect, list & download PDF reports
│   │   ├── llm.py                     # Development-only Gemini verification endpoint
│   │   └── research.py                # Development-only Tavily search & extract endpoints
│   ├── core/                          # Config, structured logging & centralized exceptions
│   ├── db/                            # Base, pooling, SessionLocal & 8 ORM models
│   ├── schemas/                       # API & domain Pydantic v2 schemas
│   └── services/
│       ├── llm/                       # Gemini client, LLMService, prompts & exceptions
│       ├── research/                  # Tavily client, search, extraction & source services
│       ├── verification/              # Claim extractor, evidence matcher, source evaluator & citation engine
│       └── reporting/                 # ReportBuilder, ChartGenerator, ReportValidator & ReportLab PDFGenerator
├── storage/reports/                   # Generated versioned PDF artifacts
├── alembic/                           # Database migrations
├── tests/                             # Pytest suites
├── .env.example
├── alembic.ini
└── requirements.txt
```

## Setup & Installation

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
createdb research_agent
alembic upgrade head
uvicorn app.main:app --reload
```

## PDF Reporting API Endpoints

- `POST /api/v1/reports/{session_id}/generate` — Build, validate, render, and store a draft PDF report version.
- `GET /api/v1/reports/{report_id}` — Retrieve report metadata and status (`draft` / `awaiting_approval`).
- `GET /api/v1/reports/{report_id}/download` — Download the generated PDF artifact safely.
- `GET /api/v1/reports/{session_id}/history` — List all generated report versions for a research session.

## Running Tests

```bash
pytest -v
```

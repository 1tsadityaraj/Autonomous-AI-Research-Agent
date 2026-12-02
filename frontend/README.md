# Autonomous AI Research Agent — Frontend Dashboard

Modern React.js (JavaScript + JSX) + Vite + Tailwind CSS + shadcn/ui dashboard for launching, monitoring, verifying, reviewing, and exporting multi-agent research reports.

## Tech Stack

- **Framework:** React 18 + Vite (JavaScript `.js` / `.jsx` only — zero TypeScript)
- **Styling:** Tailwind CSS + Radix UI primitives (shadcn/ui components)
- **Routing:** React Router DOM v6
- **Forms & Validation:** React Hook Form + Zod (`@hookform/resolvers`)
- **HTTP Client:** Axios (`src/services/api.js`)
- **Charts:** Recharts
- **Icons:** Lucide React

## Setup & Scripts

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Available scripts:

- `npm run dev` — Start Vite development server on port `5173`
- `npm run build` — Build production bundle into `dist/`
- `npm run preview` — Preview production bundle locally

## Environment Configuration

Configured in `.env.example`:

- `VITE_API_BASE_URL` (default: `http://localhost:8000/api/v1`)
- `VITE_ENABLE_DEMO_FALLBACK` (default: `true`)

> **Security:** Never place Gemini keys, Tavily keys, or database credentials in frontend `.env` files.

## Backend API Integration & Gaps

### Connected Backend Endpoints (`/api/v1`)
- `GET /health`, `GET /health/db`
- `POST /agent/research`
- `GET /agent/research/{session_id}`
- `GET /research/{session_id}/sources`
- `GET /research/{session_id}/verification`
- `GET /research/{session_id}/citations`
- `POST /reports/{session_id}/generate`
- `GET /reports/{session_id}/history`
- `GET /reports/{report_id}`
- `GET /reports/{report_id}/download`

### Pending Backend Endpoints (Handled by `src/services/mockAdapter.js` when demo fallback is active)
- `GET /research/sessions` (bulk session list/filter)
- `GET /agent/research/{session_id}/tasks`, `/findings`, `/executions`, and `/stream` (SSE)
- `GET /reviews/pending`, `POST /reviews/{report_id}/approve`, `/revise`, `/reject`
- `GET /analytics/summary`
- Authentication / user profile endpoints

# Autonomous AI Research Agent — Frontend Dashboard

React.js (JavaScript + JSX) + Vite + Tailwind CSS + shadcn/ui workspace fully integrated with the FastAPI multi-agent backend.

## Tech Stack

- **Framework:** React 18 + Vite (JavaScript `.js` / `.jsx` only — zero TypeScript)
- **Styling:** Tailwind CSS + Radix UI primitives (shadcn/ui components)
- **Routing:** React Router DOM v6
- **Forms & Validation:** React Hook Form + Zod (`@hookform/resolvers`)
- **HTTP Client:** Axios (`src/services/api.js`) with centralized error handling (`400`, `401`, `403`, `404`, `409`, `422`, `429`, `500`, timeouts, network failures)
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

> **Security:** Never place Gemini keys, Tavily keys, or database credentials in frontend `.env` files.
> **Auth Limitation:** Authentication is not currently implemented on the backend (`users` auth is outside current scope); the frontend keeps `getAccessToken()` ready in `src/services/api.js` without inventing fake login flows.

## Connected Backend Endpoints

- `GET /api/v1/health`, `GET /api/v1/health/db`
- `POST /api/v1/agent/research`, `GET /api/v1/agent/research/{session_id}`
- `GET /api/v1/research/sessions`
- `GET /api/v1/research/{session_id}/tasks`, `/findings`, `/executions`, `/sources`, `/verification`, `/citations`
- `GET /api/v1/reports`, `POST /api/v1/reports/{session_id}/generate`, `GET /api/v1/reports/{session_id}/history`, `GET /api/v1/reports/{report_id}`, `GET /api/v1/reports/{report_id}/download`
- `GET /api/v1/reviews/pending`, `GET /api/v1/reviews/{session_id}`, `GET /api/v1/reviews/{session_id}/history`, `POST /api/v1/reviews/{session_id}/approve`, `/revise`, `/reject`
- `GET /api/v1/analytics/summary`

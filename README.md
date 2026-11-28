# QueueMitra — Voice-First Indian Government Service Assistant

QueueMitra helps citizens understand Indian government service procedures, required documents, official portals, and personalized **My Visit Kits** in **English, Telugu (including Romanized Telugu), and Hindi (including Romanized Hindi)**, with Wispr Flow voice-first support.

## Technology Stack
- **Frontend**: React 19, Vite, TypeScript, Tailwind CSS, Nginx (in Docker)
- **Backend**: Python 3.13, FastAPI, Uvicorn, LangGraph
- **LLM & Search**: Groq (`openai/gpt-oss-120b`), Tavily
- **Auth & Persistence**: Supabase (Auth + PostgreSQL with Row Level Security)
- **Containers**: Docker & Docker Compose

---

## Running with Docker Compose (Recommended)

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (with Docker Compose v2+)
- Supabase project with `backend/supabase/migrations/001_auth_conversations_messages.sql` and `002_visit_kits.sql` applied
- Groq API key and Tavily API key

### 1. Configure Environment Variables
```bash
cp .env.example .env
```
Edit `.env` and fill in your credentials (never commit `.env` to Git):

| Variable | Side | Description |
|---|---|---|
| `GROQ_API_KEY` | Backend | Groq API key (`https://console.groq.com`) |
| `GROQ_MODEL` | Backend | Default: `openai/gpt-oss-120b` |
| `TAVILY_API_KEY` | Backend | Tavily web search API key (`https://tavily.com`) |
| `SUPABASE_URL` | Backend | Your Supabase project URL |
| `SUPABASE_KEY` | Backend | Your Supabase publishable/anon key |
| `VITE_SUPABASE_URL` | Frontend | Same Supabase project URL |
| `VITE_SUPABASE_PUBLISHABLE_KEY` | Frontend | Same Supabase publishable/anon key |
| `VITE_API_BASE_URL` | Frontend | Leave empty (`""`) for Docker Nginx `/api` proxy |
| `DEMO_MODE_ENABLED` | Backend | Enable one-click Demo Login (`true`) |
| `DEMO_USER_EMAIL` | Backend | Dedicated Supabase demo user email (server-side only) |
| `DEMO_USER_PASSWORD` | Backend | Dedicated Supabase demo user password (server-side only) |
| `CORS_ORIGINS` | Backend | Allowed frontend origins (e.g. `http://localhost:5173`) |

### 2. Build and Start
```bash
docker compose up --build
```
Or run in the background:
```bash
docker compose up -d --build
```

### 3. Access URLs
- **Frontend (Web App)**: `http://localhost:5173`
- **Backend (FastAPI)**: `http://localhost:8000`
- **Backend Health Check**: `http://localhost:8000/api/health`
- **Frontend → Backend Proxy**: Nginx inside the frontend container proxies `/api/*` directly to `http://backend:8000/api/*` over the internal Docker network.

### 4. Stop Containers
```bash
docker compose down
```

---

## Demo Login Setup (Hackathon Evaluation)
QueueMitra supports a **Continue as Demo User** flow:
- **Primary**: Uses Supabase Anonymous Sign-Ins if enabled in **Supabase Dashboard → Authentication → Providers → Anonymous Sign-Ins**.
- **Fallback**: Uses backend-mediated Supabase Auth (`POST /api/auth/demo-login`) with `DEMO_USER_EMAIL` / `DEMO_USER_PASSWORD` stored strictly server-side, seeding three `[Example]` conversations (*Income Certificate*, *Old-Age Pension*, *Ration Card*) under RLS.

---

## Troubleshooting
- **Port `5173` or `8000` already in use**: Stop any local Vite/Uvicorn processes before running `docker compose up`.
- **Docker build fails on `VITE_SUPABASE_URL`**: Ensure `.env` exists at the repository root before running `docker compose up --build`.
- **Backend returns `503` on Demo Login**: Verify `DEMO_USER_EMAIL` and `DEMO_USER_PASSWORD` in `.env` or enable Anonymous Sign-Ins in Supabase.
- **Database table missing (`PGRST205`)**: Run both SQL files in `backend/supabase/migrations/` inside the Supabase SQL Editor.

---

## Running Locally Without Docker
```bash
# Unified local PC server (builds frontend & serves on port 8000)
./start_server.sh
```

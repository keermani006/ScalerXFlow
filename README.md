# QueueMitra

**Speak your problem. Know what to do before you go.**

QueueMitra is an AI-powered, voice-first government-service preparation assistant designed to make public services easier to understand and access.

It helps citizens navigate government procedures by allowing them to describe their problems in natural language and receive clear, actionable guidance.

## 🎯 Goal

To simplify access to government services by bridging the gap between complex administrative procedures and citizens through multilingual conversational AI.

## ✨ Key Features

- **Voice-first Interaction:** Ask questions naturally using voice dictation through Wispr Flow or text input.
- **Multilingual Support:** Designed for Telugu, Hindi and English interactions, including regional languages written using English characters.
- **AI-powered Guidance:** Understands user queries and provides relevant government-service information.
- **Context-aware Location:** Considers the user's location and service jurisdiction to identify relevant authorities.
- **Official Information Retrieval:** Uses knowledge retrieval and targeted web research to find relevant information, prioritising official sources.
- **My Visit Kit:** Generates personalised document checklists, application steps, office information and preparation guidance.
- **Conversation History:** Saves conversations and Visit Kits so users can revisit their information.
- **One-Click Demo Access:** Allows hackathon evaluators and visitors to explore QueueMitra immediately via **Continue as Demo User** with strict user-data isolation.
- **Mobile-First Responsive UI:** Designed for phones, tablets, and desktops with touch-friendly controls, bottom-sheet location selection, and safe-area support.

## 🛠️ Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React, Vite, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI |
| AI Orchestration | LangGraph |
| LLM | Groq – GPT-OSS 120B |
| Web Research | Tavily |
| Database & Authentication | Supabase |
| Caching & Rate Limiting | Redis |
| Voice Dictation | Wispr Flow |
| Containerisation | Docker, Docker Compose, Nginx |

---

## 🚀 Quick Start with Docker

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (with Docker Compose v2+)
- A Supabase project with `backend/supabase/migrations/001_auth_conversations_messages.sql` and `002_visit_kits.sql` applied
- Groq API key and Tavily API key

### 1. Configure Environment Variables
```bash
cp .env.example .env
```
Fill in your credentials in `.env` (never commit `.env` to Git):

| Variable | Side | Description |
|---|---|---|
| `GROQ_API_KEY` | Backend | Groq API key (`https://console.groq.com`) |
| `GROQ_MODEL` | Backend | Default: `openai/gpt-oss-120b` |
| `TAVILY_API_KEY` | Backend | Tavily search API key (`https://tavily.com`) |
| `SUPABASE_URL` | Backend | Your Supabase project URL |
| `SUPABASE_KEY` | Backend | Your Supabase publishable/anon key |
| `VITE_SUPABASE_URL` | Frontend | Same Supabase project URL |
| `VITE_SUPABASE_PUBLISHABLE_KEY` | Frontend | Same Supabase publishable/anon key |
| `VITE_API_BASE_URL` | Frontend | Leave empty (`""`) for Docker Nginx `/api` proxy |
| `DEMO_MODE_ENABLED` | Backend | Enable one-click Demo Login (`true`) |
| `DEMO_USER_EMAIL` | Backend | Dedicated Supabase demo user email (server-side only) |
| `DEMO_USER_PASSWORD` | Backend | Dedicated Supabase demo user password (server-side only) |
| `CORS_ORIGINS` | Backend | Allowed frontend origins (e.g. `http://localhost:5173`) |

### 2. Build and Run
```bash
docker compose up --build
```
- **Frontend:** `http://localhost:5173`
- **Backend API:** `http://localhost:8000`
- **Health Check:** `http://localhost:8000/api/health`

Stop containers anytime:
```bash
docker compose down
```

### Running Locally Without Docker
```bash
./start_server.sh
```

---

## 🌍 Vision

QueueMitra aims to make government-service information more accessible, understandable and actionable for every citizen, regardless of their language or digital literacy.

**Less confusion. Better preparation. More confident citizens.**

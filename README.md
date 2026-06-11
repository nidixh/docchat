# DocChat — Ask AI questions about your documents

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

A full-stack AI web application: authenticated users upload documents (.txt / .md / .pdf),
manage them in a workspace, and ask questions about a selected document. Answers are
generated with **retrieval-augmented generation (RAG)** over the document's content and
**streamed token-by-token** to the browser.

Runs **100% free locally** on [Ollama](https://ollama.com); deploys to free tiers
(Render + Vercel) with the Gemini API by changing **one environment variable**.

## Table of contents

- [Screenshots](#screenshots)
- [Features](#features)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Design decisions](#design-decisions-and-why)
- [Project structure](#project-structure)
- [Getting started](#getting-started-local-100-free)
- [Running in your IDE](#running-in-your-ide)
- [Configuration reference](#configuration-reference)
- [API overview](#api-overview)
- [Testing](#testing)
- [Deployment](#deployment-free-tiers)
- [Troubleshooting](#troubleshooting)
- [Known limitations](#known-limitations-honest-list)
- [Roadmap](#roadmap)

## Screenshots

**Workspace — streamed, source-grounded answers about the selected document:**

![Workspace with streaming chat and source excerpts](docs/screenshots/workspace.png)

**Auto-generated OpenAPI docs (`/docs`) — every schema is a described Pydantic model:**

![OpenAPI documentation](docs/screenshots/docs.png)

<details>
<summary>Sign-in page</summary>

![Login page](docs/screenshots/login.png)
</details>

## Features

- **JWT authentication** — register/login with bcrypt-hashed passwords; OAuth2 password
  flow so the Swagger **Authorize** button works out of the box
- **Document workspace** — upload (.txt/.md/.pdf, ≤5 MB), list, and delete documents;
  every list state (loading / error / empty / ready) handled explicitly
- **RAG pipeline** — paragraph-aware chunking → embeddings → cosine-similarity retrieval
  → grounded prompt assembly, all per-document
- **Streaming answers** — server-sent events deliver retrieved source excerpts first,
  then the answer token-by-token, with similarity scores shown in the UI
- **Provider-swappable LLM layer** — local Ollama by default; flip `LLM_PROVIDER=gemini`
  for the cloud. The app code never knows which one is running
- **Production-grade plumbing** — Alembic migrations, structured JSON logging with
  request IDs, a single machine-readable error envelope, CORS locked to one origin
- **Tested** — 30 backend tests (pytest) + frontend component tests (Vitest), all
  runnable offline against a deterministic fake LLM provider

## Architecture

```mermaid
flowchart LR
    subgraph Browser
        UI[React + TS SPA]
    end
    subgraph Backend [FastAPI]
        API[REST + SSE API]
        AUTH[JWT auth<br/>bcrypt hashes]
        RAG[RAG service<br/>chunk · embed · cosine]
        LLM[LLMProvider interface]
    end
    subgraph Storage
        DB[(SQLite<br/>users · documents · chunks)]
        FS[(uploads/ on disk)]
    end
    subgraph Providers
        OLL[Ollama<br/>local, default]
        GEM[Gemini API<br/>free tier, prod]
    end

    UI -- "fetch + Bearer JWT" --> API
    API --> AUTH
    API --> RAG
    RAG --> LLM
    LLM -- LLM_PROVIDER=ollama --> OLL
    LLM -- LLM_PROVIDER=gemini --> GEM
    API --> DB
    API --> FS
```

Query request flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI
    participant P as LLM provider

    B->>A: POST /api/query {document_id, question}
    A->>A: auth + ownership + embedding-model check
    A->>P: embed(question)
    A->>A: cosine top-k over chunk vectors (numpy)
    A-->>B: SSE event: sources (excerpts + scores)
    A->>P: generate_stream(system + excerpts, question)
    loop each delta
        P-->>A: text fragment
        A-->>B: SSE event: token
    end
    A-->>B: SSE event: done
```

## Tech stack

| Layer | Technology | Notes |
|---|---|---|
| API | FastAPI + Pydantic v2 | Typed request/response models drive the OpenAPI docs |
| ORM / DB | SQLAlchemy 2 (typed) + SQLite | Postgres-ready: swap the connection string |
| Migrations | Alembic | `env.py` reads the app's own settings — no config drift |
| Auth | bcrypt + PyJWT | Stateless HS256 bearer tokens |
| LLM (local) | Ollama — any chat model + `nomic-embed-text` | Free, private, default |
| LLM (cloud) | Gemini API | Free tier covers chat **and** embeddings |
| HTTP client | httpx (async) | Same client for both providers |
| Frontend | React 19 + TypeScript (strict) + Vite | SPA with react-router |
| Styling | Tailwind CSS v4 | Via the `@tailwindcss/vite` plugin |
| Tests | pytest · Vitest + Testing Library | All offline, deterministic |

## Design decisions (and why)

| Decision | Why |
|---|---|
| **Provider interface, not a hardcoded LLM** | `LLMProvider` (embed + generate_stream) is the only thing the app sees. Ollama and Gemini are symmetric ~100-line httpx REST adapters; `LLM_PROVIDER` swaps them. Tests inject a deterministic fake through FastAPI dependency injection. |
| **No vector database** | Retrieval is per-document over a few hundred chunks; a numpy cosine scan is sub-millisecond. A vector DB would add an infra dependency with no measurable benefit at this scale. Embeddings live as float32 BLOBs on a `chunks` table. |
| **`bcrypt` directly, not passlib** | passlib is unmaintained (2020) and breaks with bcrypt ≥ 4.1. The direct API is ~10 lines. |
| **PyJWT + OAuth2 password flow** | Stateless HS256 tokens. Login uses `OAuth2PasswordRequestForm` so the **Authorize** button in `/docs` works out of the box. |
| **`fetch`, not axios** | The chat consumes server-sent events via `ReadableStream`, which axios can't do in browsers. One HTTP layer for everything, zero dependencies. |
| **SQLite + SQLAlchemy + Alembic** | Free, file-based, and the ORM makes a Postgres swap a connection-string change. Alembic keeps schema changes versioned. |
| **Vite proxy in dev, CORS only in prod** | Dev requests are same-origin through the proxy. In production the API allows exactly one origin (`FRONTEND_ORIGIN`) — no wildcard. |
| **Upload embeds before persisting** | If the provider is down, the upload fails atomically (503) — no orphaned files or half-indexed documents. |
| **`embedding_model` recorded per document** | Vectors from different models are incomparable. Querying a document indexed under a different provider returns 409 with a clear message instead of silently wrong retrieval. |
| **404 (not 403) for foreign documents** | Requests for another user's document id return the same 404 as a missing id, so the API never leaks which ids exist. |

## Project structure

```
backend/
  app/
    main.py           app factory: CORS, logging, error handlers, routers
    config.py         pydantic-settings — all env vars, validated at startup
    database.py       engine, session dependency, SQLite FK pragma
    api/
      deps.py         get_current_user, LLM provider dependency
      routes/         auth.py · documents.py · query.py (SSE) · health.py
    core/             security.py (bcrypt+JWT) · logging.py (JSON) · errors.py
    models/           User → Document → Chunk (SQLAlchemy 2, typed, cascade deletes)
    schemas/          Pydantic request/response models (drive /docs)
    services/
      llm/            base.py (ABC) · ollama.py · gemini.py · factory.py
      rag.py          chunking, embedding, cosine retrieval, prompt assembly
      extraction.py   txt/md/pdf → text (pypdf)
      storage.py      uploads/<user>/<uuid> file store
  alembic/            migrations (env.py reads app settings)
  tests/              pytest: auth, documents, RAG — fake provider, in-memory DB
frontend/
  src/
    api/              client.ts (typed fetch + error envelope) · query.ts (SSE) · types.ts
    context/          AuthContext + RequireAuth route guard
    hooks/            useDocuments, useChat — explicit state machines
    components/       ChatPanel · MessageBubble · DocumentList · UploadButton · ui/
    pages/            Login · Register · Workspace
    test/             Vitest setup
.vscode/              ready-to-use debug + task configs
docs/screenshots/
```

## Getting started (local, 100% free)

### Prerequisites

| Tool | Version | Purpose |
|---|---|---|
| Python | 3.11+ | backend |
| Node.js | 20+ | frontend |
| [Ollama](https://ollama.com/download) | latest | local LLM (no API key, no cost) |

Pull the two models once (≈2 GB chat model + ≈270 MB embedder):

```bash
ollama pull llama3.2
ollama pull nomic-embed-text
```

### 1. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate            # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env            # macOS/Linux: cp .env.example .env
# edit .env: set a real JWT_SECRET; adjust OLLAMA_CHAT_MODEL if your tag differs
alembic upgrade head              # creates app.db with the full schema
uvicorn app.main:app --reload --port 8000
```

Verify: http://localhost:8000/api/health → `{"status":"ok","llm_provider":"ollama"}`,
and the interactive API docs at http://localhost:8000/docs.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**, register an account, upload a document, and ask a
question. The dev server proxies `/api/*` to the backend, so no CORS setup is needed.

## Running in your IDE

### VS Code (configs included)

The repo ships with `.vscode/` configs, so setup is:

1. **Open the repo folder** (`File → Open Folder`). Install the recommended extensions
   when prompted (Python, Pylance, Tailwind CSS IntelliSense).
2. **Select the interpreter**: `Ctrl+Shift+P` → *Python: Select Interpreter* →
   `backend/.venv/Scripts/python.exe` (create the venv first — see Getting started).
3. **Run**: `Ctrl+Shift+P` → *Tasks: Run Task* → **Backend: dev server** and
   **Frontend: dev server** (each opens its own terminal).
4. **Debug the API**: press `F5` — the included *Backend: FastAPI (debug)* launch config
   starts uvicorn under the debugger; set breakpoints anywhere in `backend/app/`.
5. **Tests**: *Tasks: Run Task* → **Backend: tests** / **Frontend: tests**, or use the
   Testing sidebar after pointing it at pytest (`backend`) and Vitest (`frontend`).

### PyCharm / IntelliJ

1. Open the repo; set the project interpreter to `backend/.venv`.
2. Add a **FastAPI** (or plain Python) run configuration: module `uvicorn`,
   parameters `app.main:app --reload --port 8000`, working directory `backend/`.
3. Run the frontend from the built-in terminal: `cd frontend && npm run dev`.
4. pytest is auto-detected once the interpreter is set; right-click `backend/tests` → Run.

### Any other editor or terminal-based workflow

Everything runs from two shells — no IDE integration is required:

```bash
# shell 1                                  # shell 2
cd backend                                 cd frontend
.venv\Scripts\activate                     npm run dev
uvicorn app.main:app --reload --port 8000
```

The codebase is structured for discoverability: start at `backend/app/main.py`
(every router and middleware is wired there) and `frontend/src/App.tsx` (every route).
`backend/.env.example` and `frontend/.env.example` document all configuration.

## Configuration reference

Backend (`backend/.env`):

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `ollama` | `ollama` or `gemini` — swaps the entire AI layer |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama endpoint |
| `OLLAMA_CHAT_MODEL` | `llama3.2` | Any pulled chat model (use the exact tag, e.g. `llama3.2:3b`) |
| `OLLAMA_EMBED_MODEL` | `nomic-embed-text` | Embedding model |
| `GEMINI_API_KEY` | — | Required only when `LLM_PROVIDER=gemini` |
| `GEMINI_CHAT_MODEL` | `gemini-2.0-flash` | Cloud chat model |
| `GEMINI_EMBED_MODEL` | `gemini-embedding-001` | Cloud embedding model |
| `JWT_SECRET` | placeholder | Generate: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `JWT_EXPIRES_MINUTES` | `60` | Token lifetime |
| `DATABASE_URL` | `sqlite:///./app.db` | Any SQLAlchemy URL (Postgres works unchanged) |
| `UPLOAD_DIR` | `./uploads` | File storage root |
| `MAX_UPLOAD_BYTES` | `5242880` | Upload size cap (5 MB) |
| `FRONTEND_ORIGIN` | `http://localhost:5173` | The single origin allowed by CORS |

Frontend (`frontend/.env`):

| Variable | Default | Description |
|---|---|---|
| `VITE_API_URL` | *(empty)* | Empty in dev (proxy handles it); the deployed API URL in prod |
| `VITE_PROXY_TARGET` | `http://localhost:8000` | Dev-only: where the Vite proxy forwards `/api` |

## API overview

Interactive, auto-generated docs live at **`/docs`** — every request/response schema
below is a described Pydantic model rendered there.

| Method | Path | Description |
|---|---|---|
| POST | `/api/auth/register` | Create an account (201; 409 on duplicate email) |
| POST | `/api/auth/login` | OAuth2 password flow → JWT bearer token |
| GET | `/api/auth/me` | Current user |
| POST | `/api/documents` | Upload .txt/.md/.pdf (≤5 MB); extracts, chunks, embeds |
| GET | `/api/documents` | List my documents |
| DELETE | `/api/documents/{id}` | Delete document + file + chunks |
| POST | `/api/query` | **SSE stream**: `sources` → `token`* → `done` (or in-band `error`) |
| GET | `/api/health` | Liveness + active provider |

Errors share one envelope: `{"detail": "...", "code": "MACHINE_READABLE_CODE"}` —
e.g. `EMAIL_TAKEN`, `DOCUMENT_NOT_FOUND`, `EMBEDDING_MODEL_MISMATCH`,
`PROVIDER_UNAVAILABLE`.

## Testing

```bash
cd backend && pytest              # 30 tests: auth, documents, chunking, retrieval, SSE
cd frontend && npm test           # Vitest + Testing Library component tests
```

Backend tests run against in-memory SQLite and a deterministic fake LLM provider
(hash-based embeddings make retrieval *ranking* assertable) — no network, no Ollama,
no API keys.

## Deployment (free tiers)

Deployed shape: **Vercel** (static frontend) → **Render** (FastAPI) → **Gemini API** (LLM).

### Backend → Render

1. In Render: **New → Web Service**, pick this repo.
2. Settings: Root Directory `backend` · Build `pip install -r requirements.txt` ·
   Start `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. Environment variables:
   ```
   LLM_PROVIDER=gemini
   GEMINI_API_KEY=<from https://aistudio.google.com — free>
   JWT_SECRET=<python -c "import secrets; print(secrets.token_hex(32))">
   FRONTEND_ORIGIN=https://<your-app>.vercel.app
   ```
4. Health check path: `/api/health`.

### Frontend → Vercel

1. **New Project** from the same repo. Root Directory `frontend`, framework preset **Vite**.
2. Environment variable: `VITE_API_URL=https://<your-service>.onrender.com`
3. Deploy.

### Why CORS is configured the way it is

In dev the Vite proxy makes every request same-origin, so CORS never triggers.
In production the SPA on `*.vercel.app` calls the API on `*.onrender.com` — a true
cross-origin request. The backend's `CORSMiddleware` allows **exactly one origin**
(`FRONTEND_ORIGIN`) and the `Authorization` header. Auth uses Bearer tokens rather
than cookies, which sidesteps cross-site cookie / SameSite complications entirely.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `error while attempting to bind on address` on startup (Windows) | The port is in an excluded range. Run on another port (`--port 8010`) and set `VITE_PROXY_TARGET=http://localhost:8010` in `frontend/.env`. |
| Upload or query returns 503 `PROVIDER_UNAVAILABLE` | Ollama isn't running (`ollama serve`) or the model isn't pulled. The error message says which. |
| Ollama returns 404/501 for a model | Use the exact installed tag — `ollama list`, then set e.g. `OLLAMA_CHAT_MODEL=llama3.2:3b`. |
| Query returns 409 `EMBEDDING_MODEL_MISMATCH` | The document was indexed under a different provider. Re-upload it (see Known limitations). |
| Browser console shows CORS errors in production | `FRONTEND_ORIGIN` on the backend must exactly match the deployed frontend origin (scheme + host, no trailing slash). |
| First request after idle is slow on Render | Free-tier cold start (~30 s). Subsequent requests are normal. |

## Known limitations (honest list)

- **Embedding happens synchronously on upload** — fine at the 5 MB cap; large files
  would want a background job queue.
- **Provider switch invalidates existing documents** — vectors from different embedding
  models are incomparable; the API returns 409 and asks for a re-upload. A production
  fix would re-embed in the background.
- **Render free tier is ephemeral** — SQLite and uploads reset on redeploy/restart, and
  the service cold-starts after ~15 min idle. Fixes: a Render persistent disk or managed
  Postgres (a connection-string change, thanks to SQLAlchemy).
- **JWT in localStorage** — simple and demo-friendly, but XSS-readable; hardening would
  move to httpOnly refresh cookies.
- **Single-document retrieval only** — querying across a user's whole library would need
  re-ranking and per-document score normalization.
- **No token refresh** — sessions silently expire after `JWT_EXPIRES_MINUTES`.

## Roadmap

- Background re-embedding when the provider changes
- Multi-document querying with score normalization
- Refresh tokens + httpOnly cookie auth
- Postgres + pgvector once corpus size justifies it
- Chat history persistence per document

## License

[MIT](LICENSE)

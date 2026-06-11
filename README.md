# DocChat — Ask AI questions about your documents

A full-stack AI web application: authenticated users upload documents (.txt / .md / .pdf),
manage them in a workspace, and ask questions about a selected document. Answers are
generated with retrieval-augmented generation (RAG) over the document's content and
**streamed token-by-token** to the browser.

**Stack:** FastAPI · SQLAlchemy 2 / SQLite · Alembic · React 19 · TypeScript (strict) · Vite · Tailwind CSS v4

**LLM:** provider-abstracted — local [Ollama](https://ollama.com) by default (100% free),
swappable to the **Gemini free tier** by changing one environment variable.

## Screenshots

<!-- Capture these after running locally (instructions in Getting Started):
     docs/screenshots/login.png      — the sign-in page
     docs/screenshots/workspace.png  — document list + chat with a streamed answer
     docs/screenshots/docs.png       — the OpenAPI docs at /docs -->
| Workspace & streaming chat | Auto-generated API docs |
|---|---|
| `docs/screenshots/workspace.png` | `docs/screenshots/docs.png` |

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

## Getting started (local, 100% free)

Prerequisites: Python 3.11+, Node 20+, [Ollama](https://ollama.com) installed and running.

```bash
ollama pull llama3.2        # chat model (any chat model works)
ollama pull nomic-embed-text  # embedding model
```

**Backend**

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # then edit: set JWT_SECRET, model names if different
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

**Frontend**

```bash
cd frontend
npm install
npm run dev                     # http://localhost:5173, proxies /api to :8000
```

If your backend runs on a different port, set `VITE_PROXY_TARGET` in `frontend/.env`.

## API overview

Interactive, auto-generated docs live at **`http://localhost:8000/docs`** — every
request/response schema below is defined with Pydantic and rendered there.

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

Errors share one envelope: `{"detail": "...", "code": "MACHINE_READABLE_CODE"}`.

## Testing

```bash
cd backend && pytest            # 30 tests: auth, documents, chunking, retrieval, SSE
cd frontend && npm test         # Vitest + Testing Library component tests
```

Backend tests run against in-memory SQLite and a deterministic fake LLM provider
(hash-based embeddings make retrieval *ranking* assertable) — no network, no Ollama.

## Deployment (free tiers)

Deployed shape: **Vercel** (static frontend) → **Render** (FastAPI) → **Gemini API** (LLM).

### Backend → Render

1. Push this repo to GitHub. In Render: **New → Web Service**, pick the repo.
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
3. Deploy. (For client-side routing, Vite + Vercel handle the SPA fallback automatically.)

### Why CORS is configured the way it is

In dev the Vite proxy makes every request same-origin, so CORS never triggers.
In production the SPA on `*.vercel.app` calls the API on `*.onrender.com` — a true
cross-origin request. The backend's `CORSMiddleware` allows **exactly one origin**
(`FRONTEND_ORIGIN`) and the `Authorization` header. Auth uses Bearer tokens rather
than cookies, which sidesteps cross-site cookie / SameSite complications entirely.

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

## Project structure

```
backend/
  app/
    api/routes/     auth, documents, query (SSE), health
    core/           security (bcrypt+JWT), logging (JSON), error envelope
    models/         User → Document → Chunk (SQLAlchemy 2, typed)
    schemas/        Pydantic request/response models (drive /docs)
    services/
      llm/          LLMProvider ABC, OllamaProvider, GeminiProvider, factory
      rag.py        chunking, embedding, cosine retrieval, prompt assembly
      extraction.py txt/md/pdf → text
      storage.py    uploads/<user>/<uuid> file store
  alembic/          migrations
  tests/            pytest: auth, documents, RAG (fake provider, in-memory DB)
frontend/
  src/
    api/            typed client, SSE consumer, schema mirrors
    context/        AuthContext + route guard
    hooks/          useDocuments, useChat (explicit state machines)
    components/     ChatPanel, DocumentList, UploadButton, ui/ primitives
    pages/          Login, Register, Workspace
```

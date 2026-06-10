# DocChat — Ask AI questions about your documents

A full-stack AI web application: authenticated users upload documents (.txt / .md / .pdf),
manage them in a workspace, and ask questions about a selected document. Answers are
generated with retrieval-augmented generation (RAG) and streamed token-by-token.

**Stack:** FastAPI · SQLAlchemy/SQLite · Alembic · React · TypeScript · Vite · Tailwind CSS

**LLM:** provider-abstracted — local [Ollama](https://ollama.com) by default, swappable to
the Gemini free tier with a single environment variable.

> 🚧 Under construction — full setup guide, architecture diagrams, API overview, and
> deployment instructions land with the final docs commit.

"""Application entry point — the FastAPI app factory.

A factory (rather than module-level wiring) keeps construction explicit and
lets tests build isolated app instances with overridden dependencies.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, documents, health, query
from app.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging, request_logging_middleware


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    configure_logging()
    settings = get_settings()

    app = FastAPI(
        title="DocChat API",
        description=(
            "Upload documents and ask AI questions about them. "
            "Answers are generated with retrieval-augmented generation (RAG) "
            "over the selected document and streamed via server-sent events.\n\n"
            "Authenticate via **POST /api/auth/login**, then click **Authorize** "
            "and paste your credentials to try authenticated endpoints here."
        ),
        version="0.1.0",
    )

    # CORS: only needed for the split prod deployment (Vercel frontend →
    # Render backend). In dev the Vite proxy makes requests same-origin.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(request_logging_middleware)
    register_error_handlers(app)

    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(documents.router, prefix="/api")
    app.include_router(query.router, prefix="/api")
    return app


app = create_app()

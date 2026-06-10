"""Health check endpoint, used by deployment platforms and local smoke tests."""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.config import get_settings

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Service liveness report."""

    status: str = Field(description="Always 'ok' when the API is up.", examples=["ok"])
    llm_provider: str = Field(
        description="The active LLM provider backing /api/query.",
        examples=["ollama"],
    )


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
    description="Liveness probe reporting the active LLM provider. "
    "Used by hosting platforms (e.g. Render) to verify the service is up.",
)
def health() -> HealthResponse:
    """Report service liveness and the configured LLM provider."""
    return HealthResponse(status="ok", llm_provider=get_settings().llm_provider)

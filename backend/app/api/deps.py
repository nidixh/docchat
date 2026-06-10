"""Shared FastAPI dependencies (database session, current user)."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.errors import UnauthorizedError
from app.core.security import decode_access_token
from app.database import get_db
from app.models import User
from app.services.llm import LLMProvider, get_provider

# auto_error=False so missing credentials flow through our error envelope
# instead of FastAPI's default HTTPException shape.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession, token: Annotated[str | None, Depends(oauth2_scheme)]
) -> User:
    """Resolve the Bearer token to a User row or fail with 401."""
    if token is None:
        raise UnauthorizedError("Not authenticated")
    user_id = decode_access_token(token)
    user = db.get(User, user_id)
    if user is None:
        # Valid signature but the account no longer exists (e.g. deleted).
        raise UnauthorizedError("Invalid or expired token")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_llm_provider() -> LLMProvider:
    """Provide the active LLM backend; a dependency so tests can inject a fake."""
    return get_provider()


Llm = Annotated[LLMProvider, Depends(get_llm_provider)]

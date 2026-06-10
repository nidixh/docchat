"""Authentication endpoints: register, login, current user."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.errors import ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.schemas.auth import RegisterRequest, Token, UserRead

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an account",
    description="Register with email + password. The password is stored only "
    "as a bcrypt hash. Returns the created user; call **/auth/login** to get a token.",
    responses={409: {"description": "Email already registered"}},
)
def register(payload: RegisterRequest, db: DbSession) -> User:
    """Create a user account, rejecting duplicate emails with 409."""
    email = payload.email.lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise ConflictError("Email is already registered", code="EMAIL_TAKEN")
    user = User(email=email, hashed_password=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post(
    "/login",
    response_model=Token,
    summary="Log in",
    description="OAuth2 password flow (form-encoded, `username` = email). "
    "Returns a JWT for the `Authorization: Bearer` header — the **Authorize** "
    "button on this page uses this endpoint.",
    responses={401: {"description": "Incorrect email or password"}},
)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession
) -> Token:
    """Verify credentials and issue an access token."""
    user = db.scalar(select(User).where(User.email == form.username.lower()))
    # Same error for unknown email and wrong password — no account enumeration.
    if user is None or not verify_password(form.password, user.hashed_password):
        raise UnauthorizedError("Incorrect email or password", code="BAD_CREDENTIALS")
    return Token(access_token=create_access_token(user.id))


@router.get(
    "/me",
    response_model=UserRead,
    summary="Current user",
    description="Return the account belonging to the presented Bearer token.",
)
def me(current_user: CurrentUser) -> User:
    """Return the authenticated user."""
    return current_user

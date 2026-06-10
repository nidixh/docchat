"""Request/response schemas for authentication endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    """Payload for creating a new account."""

    email: EmailStr = Field(
        description="Login email; must be unique.",
        examples=["ada@example.com"],
    )
    password: str = Field(
        min_length=8,
        max_length=72,
        description=(
            "Plaintext password, 8–72 characters. Only the bcrypt hash is "
            "stored (72 is bcrypt's input limit)."
        ),
        examples=["correct-horse-battery"],
    )


class UserRead(BaseModel):
    """Public view of a user account — never exposes the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Unique user id.")
    email: EmailStr = Field(description="The user's login email.")
    created_at: datetime = Field(description="Account creation timestamp (UTC).")


class Token(BaseModel):
    """Bearer token returned by login; send as `Authorization: Bearer <token>`."""

    access_token: str = Field(description="Signed JWT carrying the user id.")
    token_type: str = Field(
        default="bearer", description="Always 'bearer'.", examples=["bearer"]
    )

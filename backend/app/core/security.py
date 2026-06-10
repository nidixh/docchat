"""Password hashing (bcrypt) and JWT creation/validation (PyJWT).

bcrypt is used directly rather than through passlib: passlib has been
unmaintained since 2020 and is incompatible with bcrypt >= 4.1, and the
direct API is only a few lines. Tokens are stateless HS256 JWTs whose
``sub`` claim carries the user id.
"""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import get_settings
from app.core.errors import UnauthorizedError

ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    """Hash a plaintext password with bcrypt (salt generated per call)."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, hashed: str) -> bool:
    """Constant-time check of a plaintext password against its bcrypt hash."""
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("ascii"))


def create_access_token(user_id: int) -> str:
    """Issue a signed JWT for the given user id, expiring per settings."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expires_minutes),
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> int:
    """Validate a JWT and return the user id it carries.

    Raises:
        UnauthorizedError: if the token is expired, malformed, or has a bad
            signature. The message is deliberately generic — distinguishing
            failure modes would only help an attacker.
    """
    settings = get_settings()
    try:
        claims = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
        return int(claims["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError) as exc:
        raise UnauthorizedError("Invalid or expired token") from exc

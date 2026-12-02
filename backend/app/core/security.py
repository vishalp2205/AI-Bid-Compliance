"""
Password hashing and JWT issuing/decoding.

Deliberately small: one way to hash, one way to verify, one way to mint a
token, one way to read it back. No refresh tokens in Phase 1 -- tokens simply
last a working day (ACCESS_TOKEN_EXPIRE_MINUTES defaults to 480).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

# bcrypt is the industry default and passlib handles the salting for us.
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain_password: str) -> str:
    """Return a bcrypt hash. bcrypt silently truncates past 72 bytes, so cap it."""
    return pwd_context.hash(plain_password[:72])


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Constant-time comparison of a candidate password against a stored hash."""
    try:
        return pwd_context.verify(plain_password[:72], hashed_password)
    except ValueError:
        # Malformed hash in the database -- treat as a failed login, never a 500.
        return False


def create_access_token(
    subject: str,
    role: str,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """
    Mint a signed JWT.

    subject -- the user's id, as a string (the JWT spec wants "sub" to be a string)
    role    -- officer | admin | viewer, copied into the token so route guards
               do not need a database round-trip on every request
    """
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))

    claims: dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "iss": "codestrix-bid-compliance",
    }
    if extra_claims:
        claims.update(extra_claims)

    return jwt.encode(claims, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Return the claims dict, or None if the token is invalid/expired/tampered."""
    try:
        return jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            issuer="codestrix-bid-compliance",
        )
    except JWTError:
        return None

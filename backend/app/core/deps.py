"""
FastAPI dependencies: current user, role guards, request context.

Usage in a router:

    @router.post("/decide", dependencies=[Depends(require_roles(UserRole.OFFICER, UserRole.ADMIN))])
    def decide(user: User = Depends(get_current_user)): ...
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User

# auto_error=False so we can raise our own 401 with a consistent body.
bearer_scheme = HTTPBearer(auto_error=False)

CREDENTIALS_EXCEPTION = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials.",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the bearer token to a live, active user row."""
    if credentials is None or not credentials.credentials:
        raise CREDENTIALS_EXCEPTION

    claims = decode_access_token(credentials.credentials)
    if claims is None:
        raise CREDENTIALS_EXCEPTION

    user_id = claims.get("sub")
    if not user_id:
        raise CREDENTIALS_EXCEPTION

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise CREDENTIALS_EXCEPTION

    return user


def require_roles(*roles: UserRole) -> Callable[..., User]:
    """
    Build a dependency that allows only the given roles.

    Admin is deliberately NOT auto-granted everywhere -- each route states the
    roles it accepts, so the permission model is readable at the call site.
    """
    allowed = {r.value for r in roles}

    def _guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"This action requires one of these roles: {', '.join(sorted(allowed))}. "
                    f"You are signed in as '{user.role}'."
                ),
            )
        return user

    return _guard


# Convenience aliases used across the routers.
require_officer = require_roles(UserRole.OFFICER, UserRole.ADMIN)
require_admin = require_roles(UserRole.ADMIN)
require_any_user = require_roles(UserRole.OFFICER, UserRole.ADMIN, UserRole.VIEWER)


def client_context(request: Request) -> dict[str, str | None]:
    """IP and user agent, recorded on audit events."""
    return {
        "ip_address": request.client.host if request.client else None,
        "user_agent": request.headers.get("user-agent"),
    }

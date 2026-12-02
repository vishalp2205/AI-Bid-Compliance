"""Sign-in, current-user lookup, and the demo credentials the login screen shows."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import client_context, get_current_user
from app.core.logging import get_logger
from app.core.security import create_access_token, verify_password
from app.db.session import get_db
from app.models.enums import AuditAction
from app.models.user import User
from app.schemas.auth import DemoCredential, LoginRequest, TokenResponse, UserPublic
from app.services.audit import record_event

router = APIRouter(prefix="/auth", tags=["auth"])
log = get_logger(__name__)


@router.post("/login", response_model=TokenResponse, summary="Exchange credentials for a JWT")
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))

    # Same message for "no such user" and "wrong password" so the endpoint
    # cannot be used to enumerate valid accounts.
    if user is None or not verify_password(payload.password, user.hashed_password):
        log.warning("login_failed", extra={"email": payload.email})
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Contact your administrator.",
        )

    token = create_access_token(subject=user.id, role=user.role)

    ctx = client_context(request)
    record_event(
        db,
        action=AuditAction.LOGIN,
        actor=user,
        entity_type="user",
        entity_id=user.id,
        summary=f"{user.email} signed in",
        ip_address=ctx["ip_address"],
        user_agent=ctx["user_agent"],
    )
    log.info("login_success", extra={"user_id": user.id, "role": user.role})

    return TokenResponse(
        access_token=token,
        expires_in_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserPublic.model_validate(user),
    )


@router.get("/me", response_model=UserPublic, summary="Who am I")
def me(user: User = Depends(get_current_user)) -> UserPublic:
    return UserPublic.model_validate(user)


@router.get(
    "/demo-credentials",
    response_model=list[DemoCredential],
    summary="Seeded demo logins (non-production only)",
)
def demo_credentials() -> list[DemoCredential]:
    """
    Returned so the login page can display working credentials during the
    hackathon demo. Refuses to expose anything when ENVIRONMENT=production.
    """
    if settings.ENVIRONMENT == "production":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not available in production.",
        )

    pw = settings.SEED_DEMO_PASSWORD
    return [
        DemoCredential(
            label="Procurement Officer", email="officer@demo.codestrix.in", password=pw, role="officer"
        ),
        DemoCredential(
            label="Administrator", email="admin@demo.codestrix.in", password=pw, role="admin"
        ),
        DemoCredential(
            label="Auditor (read-only)", email="viewer@demo.codestrix.in", password=pw, role="viewer"
        ),
    ]

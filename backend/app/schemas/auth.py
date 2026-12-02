"""Login request/response bodies."""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: UserPublic


class UserPublic(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    designation: str | None = None
    organisation: str | None = None
    is_active: bool

    model_config = {"from_attributes": True}


class DemoCredential(BaseModel):
    """Displayed on the login screen so judges can sign in without a handout."""

    label: str
    email: str
    password: str
    role: str


TokenResponse.model_rebuild()

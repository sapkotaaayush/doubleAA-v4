"""
Authentication routes: signup, login, current-user.

Signup validates:
  - email format (pydantic EmailStr)
  - email uniqueness (Mongo unique index + pre-check for nicer error)
  - password min length
  - display_name optional; defaults to email prefix on the fly

Login returns a JWT plus the public user record so the frontend can hydrate
its UI without a second round-trip.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from auth import (
    create_token,
    get_current_user,
    hash_password,
    public_user,
    verify_password,
)
from db import get_db


router = APIRouter(prefix="/auth", tags=["auth"])


class SignupRequest(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: Optional[str] = Field(default=None, max_length=60)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AuthResponse(BaseModel):
    token: str
    user: Dict[str, Any]


@router.post("/signup", response_model=AuthResponse, status_code=201)
async def signup(body: SignupRequest) -> AuthResponse:
    db = get_db()
    email_lower = body.email.lower().strip()

    # Pre-check for a friendlier error than a generic "duplicate key".
    existing = await db.users.find_one({"email": email_lower})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    doc = {
        "email": email_lower,
        "password_hash": hash_password(body.password),
        "display_name": (body.display_name or "").strip() or None,
        "created_at": datetime.now(tz=timezone.utc),
    }
    result = await db.users.insert_one(doc)
    doc["_id"] = result.inserted_id

    token = create_token(str(result.inserted_id))
    return AuthResponse(token=token, user=public_user(doc))


@router.post("/login", response_model=AuthResponse)
async def login(body: LoginRequest) -> AuthResponse:
    db = get_db()
    email_lower = body.email.lower().strip()
    user = await db.users.find_one({"email": email_lower})
    # Generic error on purpose — don't leak whether the email exists.
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )
    token = create_token(str(user["_id"]))
    return AuthResponse(token=token, user=public_user(user))


@router.get("/me")
async def me(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """Return the current user. Used by the frontend to validate stored JWT on mount."""
    return public_user(user)

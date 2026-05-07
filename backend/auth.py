"""
Authentication primitives.

Bcrypt for password hashing (cost factor 12) and PyJWT for token issuance.
Tokens are HS256-signed, contain {sub: user_id, exp: <n_days_from_now>},
and are sent via the Authorization header.

`get_current_user` is a FastAPI dependency: any route that declares
`user = Depends(get_current_user)` becomes authenticated — the JWT is decoded,
the user is loaded from Mongo, and the user dict is passed in. Requests
without a valid token get a 401.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import bcrypt
import jwt
from bson import ObjectId
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from db import get_db


# FastAPI's HTTPBearer extracts Authorization: Bearer <token> automatically
# and returns a 403 if the header is missing. We map that to 401 in the
# dependency for consistency.
_bearer_scheme = HTTPBearer(auto_error=False)


# --------------------------------------------------------------------------- #
# Password hashing                                                            #
# --------------------------------------------------------------------------- #

def hash_password(password: str) -> str:
    """Bcrypt-hash a password. Cost 12 (~250ms/hash, industry standard)."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Constant-time password comparison via bcrypt."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        # Malformed hash in the DB — treat as failed auth rather than crash.
        return False


# --------------------------------------------------------------------------- #
# JWT                                                                          #
# --------------------------------------------------------------------------- #

def _jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET", "")
    if not secret or secret == "change-me-to-a-long-random-string-in-production":
        # Allow it in dev but scream about it. In prod this should be a hard fail.
        # Use a clearly-fake default so devs who forget to set one notice.
        return "dev-only-insecure-secret-do-not-use-in-production"
    return secret


def _jwt_expiry() -> timedelta:
    days = int(os.getenv("JWT_EXPIRY_DAYS", "7"))
    return timedelta(days=days)


def create_token(user_id: str) -> str:
    """Issue a JWT for the given user id. Expiry from JWT_EXPIRY_DAYS env."""
    payload = {
        "sub": str(user_id),
        "exp": datetime.now(tz=timezone.utc) + _jwt_expiry(),
        "iat": datetime.now(tz=timezone.utc),
    }
    return jwt.encode(payload, _jwt_secret(), algorithm="HS256")


def decode_token(token: str) -> Dict[str, Any]:
    """Decode a JWT, raising HTTP 401 for any issue (expired, malformed, ...)."""
    try:
        return jwt.decode(token, _jwt_secret(), algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )


# --------------------------------------------------------------------------- #
# FastAPI dependency                                                          #
# --------------------------------------------------------------------------- #

async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> Dict[str, Any]:
    """
    Decode the bearer token, load the user from Mongo, return their record.
    Routes use this via `user = Depends(get_current_user)`.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Malformed token.")
    try:
        oid = ObjectId(user_id)
    except Exception:
        raise HTTPException(status_code=401, detail="Malformed token subject.")

    db = get_db()
    user = await db.users.find_one({"_id": oid})
    if user is None:
        raise HTTPException(status_code=401, detail="User no longer exists.")
    return user


def public_user(user: Dict[str, Any]) -> Dict[str, Any]:
    """Serialize a user document for API responses — strips the password hash."""
    return {
        "id": str(user["_id"]),
        "email": user["email"],
        "display_name": user.get("display_name") or user["email"].split("@")[0],
        "created_at": user["created_at"].isoformat() if user.get("created_at") else None,
    }

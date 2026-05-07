"""
MongoDB connection and index management.

Uses Motor (the async MongoDB driver) so database calls don't block FastAPI's
event loop. Connection settings come from environment variables — see
`.env.example`.

Two collections:
  - users:   { email, password_hash, display_name, created_at }
  - history: { user_id, title, pdf_filename, created_at,
               question_count, average_score, submissions[] }

Indexes are created at startup via `ensure_indexes()` called from the FastAPI
lifespan. These are idempotent — safe to run on every boot.
"""

from __future__ import annotations

import os
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase


_client: Optional[AsyncIOMotorClient] = None
_db: Optional[AsyncIOMotorDatabase] = None


def get_db() -> AsyncIOMotorDatabase:
    """Return the initialized database handle. Raises if connect() hasn't run."""
    if _db is None:
        raise RuntimeError("Database not initialized. Call connect() first.")
    return _db


async def connect() -> AsyncIOMotorDatabase:
    """Open the MongoDB connection and cache the database handle."""
    global _client, _db
    uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    db_name = os.getenv("MONGO_DB_NAME", "answer_analyzer")
    _client = AsyncIOMotorClient(uri, serverSelectionTimeoutMS=5000)
    # Touch the server so a misconfigured URI fails loudly at startup rather than
    # on the first real request.
    await _client.admin.command("ping")
    _db = _client[db_name]
    return _db


async def disconnect() -> None:
    """Close the MongoDB connection on shutdown."""
    global _client, _db
    if _client is not None:
        _client.close()
    _client = None
    _db = None


async def ensure_indexes() -> None:
    """
    Create required indexes. Idempotent — Mongo will skip existing ones.

    - users.email: unique, used for signup uniqueness check and login lookup
    - history: compound (user_id ASC, created_at DESC) for the "my past
      analyses, newest first" query
    """
    db = get_db()
    await db.users.create_index("email", unique=True)
    await db.history.create_index([("user_id", 1), ("created_at", -1)])

"""Async SQLAlchemy engine/session factory + URL normalization.

Portable across dialects by construction — the only difference between local and hosted is the
`DATABASE_URL` (sqlite+aiosqlite vs postgresql+asyncpg). The URL normalizer accepts libpq-style
Postgres URLs (as pasted from Neon/Supabase/etc.) and adapts them for the asyncpg driver.
"""

from __future__ import annotations

import ssl
from collections.abc import AsyncGenerator
from datetime import datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import uuid4

from sqlalchemy import DateTime, String, event, func
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.config import Settings, get_settings

# libpq query params that asyncpg does not understand and must be stripped from the URL.
_LIBPQ_ONLY_PARAMS = {"sslmode", "channel_binding", "gssencmode", "options"}


class Base(DeclarativeBase):
    """Declarative base — the metadata registry all ORM models attach to."""


class Entity(Base):
    """Abstract base for domain entities: UUID string PK + created_at. Portable across dialects."""

    __abstract__ = True

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


def normalize_db_url(raw: str) -> tuple[str, dict]:
    """Return (sqlalchemy_url, connect_args) for a raw DATABASE_URL.

    - Rewrites bare `postgres(ql)://` and psycopg URLs to the `postgresql+asyncpg://` driver.
    - Strips libpq-only params (sslmode/channel_binding/...) that asyncpg rejects, translating a
      non-disabled sslmode into a verifying SSL context (required by Neon/hosted Postgres).
    - Passes SQLite and already-async URLs through unchanged.
    """
    parts = urlsplit(raw)
    scheme = parts.scheme
    connect_args: dict = {}

    is_postgres = scheme.startswith("postgres")
    if not is_postgres:
        # SQLite: wait on locks rather than erroring, so the concurrent pipeline (Phase 8) is safe.
        if scheme.startswith("sqlite"):
            connect_args["timeout"] = 30
        return raw, connect_args

    if "+" not in scheme:
        scheme = "postgresql+asyncpg"

    query_pairs = parse_qsl(parts.query, keep_blank_values=True)
    sslmode = None
    kept_pairs = []
    for key, value in query_pairs:
        if key == "sslmode":
            sslmode = value
        if key in _LIBPQ_ONLY_PARAMS:
            continue
        kept_pairs.append((key, value))

    if sslmode != "disable":
        connect_args["ssl"] = ssl.create_default_context()

    new_url = urlunsplit(
        (scheme, parts.netloc, parts.path, urlencode(kept_pairs), parts.fragment)
    )
    return new_url, connect_args


def make_engine_from_url(url: str) -> AsyncEngine:
    normalized, connect_args = normalize_db_url(url)
    engine = create_async_engine(
        normalized, future=True, echo=False, connect_args=connect_args
    )
    if normalized.startswith("sqlite"):
        # WAL mode lets the concurrent pipeline (generation + progress tracker + status polling)
        # read and write at once instead of hitting "database is locked".
        @event.listens_for(engine.sync_engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _record):  # noqa: ANN001
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA busy_timeout=30000")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.close()

    return engine


def make_engine(settings: Settings | None = None) -> AsyncEngine:
    settings = settings or get_settings()
    return make_engine_from_url(settings.database_url)


def make_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


# Module-level engine/sessionmaker for the running app.
engine: AsyncEngine = make_engine()
SessionLocal: async_sessionmaker[AsyncSession] = make_sessionmaker(engine)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding a scoped async session."""
    async with SessionLocal() as session:
        yield session


def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    """FastAPI dependency returning the app sessionmaker (overridable in tests).

    Background pipeline tasks need to open many sessions, so they take the factory, not one session.
    """
    return SessionLocal

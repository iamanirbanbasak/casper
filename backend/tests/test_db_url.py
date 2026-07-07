"""Phase 1: DB URL normalizer — libpq-style Postgres URLs adapt to the asyncpg driver."""

from __future__ import annotations

from app.db.base import normalize_db_url


def test_sqlite_passthrough() -> None:
    url, args = normalize_db_url("sqlite+aiosqlite:///./crucible.db")
    assert url == "sqlite+aiosqlite:///./crucible.db"
    # SQLite gets a busy timeout so the concurrent pipeline waits on locks instead of erroring.
    assert args == {"timeout": 30}


def test_bare_postgres_gets_asyncpg_and_ssl() -> None:
    raw = "postgresql://u:p@host/db?sslmode=require&channel_binding=require"
    url, args = normalize_db_url(raw)
    assert url.startswith("postgresql+asyncpg://")
    assert "sslmode" not in url  # libpq-only param stripped
    assert "channel_binding" not in url
    assert "ssl" in args  # translated to an SSL context


def test_postgres_scheme_alias() -> None:
    url, _ = normalize_db_url("postgres://u:p@host/db")
    assert url.startswith("postgresql+asyncpg://")


def test_sslmode_disable_has_no_ssl() -> None:
    url, args = normalize_db_url("postgresql://u:p@host/db?sslmode=disable")
    assert "ssl" not in args

"""Shared pytest fixtures.

The `db_session` fixture is parametrized over dialects: SQLite always, plus Postgres when
`TEST_DATABASE_URL` is set (e.g. the Neon URL). This proves the schema + CRUD are portable with a
connection-string swap only, per the Phase 1 Definition of Done.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from cryptography.fernet import Fernet

# Ensure an encryption key exists before app.config is cached anywhere.
os.environ.setdefault("ENCRYPTION_KEY", Fernet.generate_key().decode())
# Isolate object storage to a temp dir so tests never write under the repo.
os.environ.setdefault("STORAGE_DIR", tempfile.mkdtemp(prefix="crucible-store-"))

from app.config import get_settings  # noqa: E402
from app.db.base import Base, make_engine_from_url, make_sessionmaker  # noqa: E402
import app.db.models  # noqa: E402,F401  # register models on Base.metadata

get_settings.cache_clear()


def _dialect_params() -> list[tuple[str, str | None]]:
    params: list[tuple[str, str | None]] = [("sqlite", None)]
    pg = os.getenv("TEST_DATABASE_URL")
    if pg:
        params.append(("postgres", pg))
    return params


@pytest_asyncio.fixture(params=_dialect_params(), ids=lambda p: p[0])
async def db_session(request, tmp_path_factory) -> AsyncGenerator:
    kind, url = request.param
    if kind == "sqlite":
        db_file = tmp_path_factory.mktemp("db") / "test.db"
        url = f"sqlite+aiosqlite:///{db_file}"

    engine = make_engine_from_url(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    sessionmaker = make_sessionmaker(engine)
    try:
        async with sessionmaker() as session:
            yield session
    finally:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await engine.dispose()


@pytest_asyncio.fixture
async def api_client(tmp_path) -> AsyncGenerator:
    """httpx AsyncClient bound to the ASGI app, with get_session overridden onto a temp SQLite DB.

    Uses ASGITransport (not TestClient) so the app runs in the same event loop as the test — keeping
    the async engine loop-consistent.
    """
    from httpx import ASGITransport, AsyncClient

    from app.db.base import get_session, get_sessionmaker
    from app.main import app

    url = f"sqlite+aiosqlite:///{tmp_path / 'api.db'}"
    engine = make_engine_from_url(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessionmaker = make_sessionmaker(engine)

    async def _override() -> AsyncGenerator:
        async with sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override
    app.dependency_overrides[get_sessionmaker] = lambda: sessionmaker
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
    await engine.dispose()


@pytest_asyncio.fixture
async def api_client_and_db(tmp_path):
    """Like api_client, but also yields the sessionmaker so a test can seed the same DB directly."""
    from httpx import ASGITransport, AsyncClient

    from app.db.base import get_session, get_sessionmaker
    from app.main import app

    url = f"sqlite+aiosqlite:///{tmp_path / 'apidb.db'}"
    engine = make_engine_from_url(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessionmaker = make_sessionmaker(engine)

    async def _override() -> AsyncGenerator:
        async with sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override
    app.dependency_overrides[get_sessionmaker] = lambda: sessionmaker
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, sessionmaker
    app.dependency_overrides.clear()
    await engine.dispose()

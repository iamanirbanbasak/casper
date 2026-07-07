"""Phase 0 DoD: async DB connectivity + schema + CRUD roundtrip on SQLite."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AppMeta


async def test_app_meta_roundtrip(db_session: AsyncSession) -> None:
    db_session.add(AppMeta(key="schema", value="phase-0"))
    await db_session.commit()

    row = (await db_session.execute(select(AppMeta).where(AppMeta.key == "schema"))).scalar_one()
    assert row.value == "phase-0"
    assert row.id is not None
    assert row.created_at is not None


async def test_app_meta_unique_key(db_session: AsyncSession) -> None:
    db_session.add(AppMeta(key="dup", value="a"))
    await db_session.commit()

    db_session.add(AppMeta(key="dup", value="b"))
    import pytest
    from sqlalchemy.exc import IntegrityError

    with pytest.raises(IntegrityError):
        await db_session.commit()

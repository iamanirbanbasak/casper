"""Async repository layer — CRUD over the pluggable database.

A generic `BaseRepository` covers the common cases; per-aggregate subclasses add query methods as
phases need them. All methods take an `AsyncSession` so transaction scope stays with the caller.
"""

from __future__ import annotations

from typing import Generic, TypeVar

from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base
from app.db.models import (
    AgentProfile,
    EngineRoleAssignment,
    ProviderCredential,
    Run,
    Scenario,
    TargetAgent,
    Transcript,
    Verdict,
)

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    model: type[ModelT]

    def __init__(self, model: type[ModelT] | None = None) -> None:
        if model is not None:
            self.model = model

    async def add(self, session: AsyncSession, entity: ModelT) -> ModelT:
        session.add(entity)
        await session.flush()
        return entity

    async def get(self, session: AsyncSession, entity_id: str) -> ModelT | None:
        return await session.get(self.model, entity_id)

    async def list(self, session: AsyncSession, *, limit: int | None = None) -> list[ModelT]:
        stmt = select(self.model)
        if limit is not None:
            stmt = stmt.limit(limit)
        return list((await session.execute(stmt)).scalars().all())

    async def count(self, session: AsyncSession) -> int:
        return int((await session.execute(select(func.count()).select_from(self.model))).scalar_one())

    async def delete(self, session: AsyncSession, entity_id: str) -> bool:
        result = await session.execute(
            sa_delete(self.model).where(self.model.id == entity_id)
        )
        return bool(result.rowcount)


class ProviderCredentialRepository(BaseRepository[ProviderCredential]):
    model = ProviderCredential


class EngineRoleAssignmentRepository(BaseRepository[EngineRoleAssignment]):
    model = EngineRoleAssignment

    async def get_by_role(self, session: AsyncSession, role: str) -> EngineRoleAssignment | None:
        stmt = select(self.model).where(self.model.role == role)
        return (await session.execute(stmt)).scalar_one_or_none()


class TargetAgentRepository(BaseRepository[TargetAgent]):
    model = TargetAgent


class AgentProfileRepository(BaseRepository[AgentProfile]):
    model = AgentProfile

    async def get_by_target(self, session: AsyncSession, target_id: str) -> AgentProfile | None:
        stmt = select(self.model).where(self.model.target_agent_id == target_id)
        return (await session.execute(stmt)).scalar_one_or_none()


class RunRepository(BaseRepository[Run]):
    model = Run


class ScenarioRepository(BaseRepository[Scenario]):
    model = Scenario

    async def list_for_run(self, session: AsyncSession, run_id: str) -> list[Scenario]:
        stmt = select(self.model).where(self.model.run_id == run_id)
        return list((await session.execute(stmt)).scalars().all())


class TranscriptRepository(BaseRepository[Transcript]):
    model = Transcript


class VerdictRepository(BaseRepository[Verdict]):
    model = Verdict

    async def list_for_run(self, session: AsyncSession, run_id: str) -> list[Verdict]:
        stmt = select(self.model).where(self.model.run_id == run_id)
        return list((await session.execute(stmt)).scalars().all())

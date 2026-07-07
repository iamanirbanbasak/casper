"""Step 1 API — assign engine roles (generator/critic/simulator/judge) to registered models."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_session
from app.db.models import EngineRoleAssignment
from app.db.repository import EngineRoleAssignmentRepository, ProviderCredentialRepository
from app.domain.enums import EngineRole
from app.domain.schemas import EngineRoleAssignmentCreate, EngineRoleAssignmentRead

router = APIRouter(prefix="/engine-roles", tags=["engine-roles"])
_repo = EngineRoleAssignmentRepository()
_cred_repo = ProviderCredentialRepository()


def _to_read(a: EngineRoleAssignment) -> EngineRoleAssignmentRead:
    return EngineRoleAssignmentRead(
        id=a.id,
        role=a.role,
        credential_id=a.credential_id,
        model=a.model,
        params=a.params,
        created_at=a.created_at,
    )


async def _upsert(
    session: AsyncSession, role: str, credential_id: str, model: str, params: dict | None
) -> EngineRoleAssignment:
    if await _cred_repo.get(session, credential_id) is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown credential_id")
    existing = await _repo.get_by_role(session, role)
    if existing is not None:
        existing.credential_id = credential_id
        existing.model = model
        existing.params = params
        return existing
    assignment = EngineRoleAssignment(
        role=role, credential_id=credential_id, model=model, params=params
    )
    await _repo.add(session, assignment)
    return assignment


@router.put("", response_model=EngineRoleAssignmentRead)
async def assign_role(
    payload: EngineRoleAssignmentCreate, session: AsyncSession = Depends(get_session)
) -> EngineRoleAssignmentRead:
    """Assign (or re-assign) one engine role to a credential + model."""
    assignment = await _upsert(
        session, payload.role.value, payload.credential_id, payload.model, payload.params
    )
    await session.commit()
    return _to_read(assignment)


class AssignAllRequest(BaseModel):
    credential_id: str
    model: str
    params: dict | None = None


@router.put("/assign-all", response_model=list[EngineRoleAssignmentRead])
async def assign_all_roles(
    payload: AssignAllRequest, session: AsyncSession = Depends(get_session)
) -> list[EngineRoleAssignmentRead]:
    """Point every engine role at one credential + model (convenient for single-provider BYOK)."""
    assignments = []
    for role in EngineRole:
        assignments.append(
            await _upsert(session, role.value, payload.credential_id, payload.model, payload.params)
        )
    await session.commit()
    return [_to_read(a) for a in assignments]


@router.get("", response_model=list[EngineRoleAssignmentRead])
async def list_roles(
    session: AsyncSession = Depends(get_session),
) -> list[EngineRoleAssignmentRead]:
    return [_to_read(a) for a in await _repo.list(session)]

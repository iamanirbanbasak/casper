"""Step 2A API — register the target agent under test (connector), live-validated before persist."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.connectors.base import TargetConfig
from app.connectors.validation import validate_target
from app.db.base import get_session
from app.db.models import TargetAgent
from app.db.repository import TargetAgentRepository
from app.domain.schemas import TargetAgentCreate, TargetAgentRead

router = APIRouter(prefix="/targets", tags=["targets"])
_repo = TargetAgentRepository()


def _to_read(t: TargetAgent) -> TargetAgentRead:
    return TargetAgentRead(
        id=t.id,
        name=t.name,
        connector_mode=t.connector_mode,
        endpoint_url=t.endpoint_url,
        mapping_config=t.mapping_config,
        statefulness=t.statefulness,
        rate_limit=t.rate_limit,
        has_auth=bool(t.auth),
        validated_at=t.validated_at,
        created_at=t.created_at,
    )


def _config_from_create(payload: TargetAgentCreate) -> TargetConfig:
    return TargetConfig(
        endpoint_url=payload.endpoint_url,
        connector_mode=payload.connector_mode.value,
        statefulness=payload.statefulness.value,
        mapping_config=payload.mapping_config,
        auth=payload.auth,
    )


@router.post("", response_model=TargetAgentRead, status_code=status.HTTP_201_CREATED)
async def register_target(
    payload: TargetAgentCreate, session: AsyncSession = Depends(get_session)
) -> TargetAgentRead:
    result = await validate_target(_config_from_create(payload))
    if not result.ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Target validation failed: {result.error}",
        )

    target = TargetAgent(
        name=payload.name,
        connector_mode=payload.connector_mode.value,
        endpoint_url=payload.endpoint_url,
        auth=payload.auth,
        mapping_config=payload.mapping_config,
        statefulness=payload.statefulness.value,
        rate_limit=payload.rate_limit,
        validated_at=datetime.now(timezone.utc),
    )
    await _repo.add(session, target)
    await session.commit()
    return _to_read(target)


@router.get("", response_model=list[TargetAgentRead])
async def list_targets(session: AsyncSession = Depends(get_session)) -> list[TargetAgentRead]:
    return [_to_read(t) for t in await _repo.list(session)]


@router.post("/{target_id}/validate", response_model=TargetAgentRead)
async def revalidate_target(
    target_id: str, session: AsyncSession = Depends(get_session)
) -> TargetAgentRead:
    target = await _repo.get(session, target_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target not found")

    result = await validate_target(TargetConfig.from_model(target))
    if not result.ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Target validation failed: {result.error}",
        )
    target.validated_at = datetime.now(timezone.utc)
    await session.commit()
    return _to_read(target)


@router.delete("/{target_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_target(
    target_id: str, session: AsyncSession = Depends(get_session)
) -> None:
    deleted = await _repo.delete(session, target_id)
    await session.commit()
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target not found")

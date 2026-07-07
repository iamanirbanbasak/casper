"""Step 2B API — agent profile ingestion: upload MD docs (stored), extract structured profile, read."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_session
from app.db.models import AgentProfile
from app.db.repository import AgentProfileRepository, TargetAgentRepository
from app.domain.schemas import AgentProfileRead
from app.profiles.extract import ProfileDoc, extract_profile
from app.storage import get_storage

router = APIRouter(prefix="/targets/{target_id}/profile", tags=["profiles"])
_profiles = AgentProfileRepository()
_targets = TargetAgentRepository()


def _to_read(p: AgentProfile) -> AgentProfileRead:
    return AgentProfileRead(
        id=p.id,
        target_agent_id=p.target_agent_id,
        raw_docs=p.raw_docs,
        profile=p.profile,
        created_at=p.created_at,
    )


async def _require_target(session: AsyncSession, target_id: str) -> None:
    if await _targets.get(session, target_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target not found")


async def _get_or_create(session: AsyncSession, target_id: str) -> AgentProfile:
    profile = await _profiles.get_by_target(session, target_id)
    if profile is None:
        profile = AgentProfile(target_agent_id=target_id, raw_docs=[])
        await _profiles.add(session, profile)
    return profile


@router.post("/docs", response_model=AgentProfileRead, status_code=status.HTTP_201_CREATED)
async def upload_docs(
    target_id: str,
    files: list[UploadFile] = File(...),
    session: AsyncSession = Depends(get_session),
) -> AgentProfileRead:
    """Upload one or more MD docs; stored via the pluggable storage backend, refs kept on the profile."""
    await _require_target(session, target_id)
    storage = get_storage()

    profile = await _get_or_create(session, target_id)
    docs = list(profile.raw_docs or [])
    for upload in files:
        content = await upload.read()
        name = upload.filename or "document.md"
        key = f"profiles/{target_id}/{name}"
        storage.put(key, content)
        docs.append({"name": name, "storage_key": key})
    profile.raw_docs = docs
    await session.commit()
    return _to_read(profile)


@router.post("/extract", response_model=AgentProfileRead)
async def extract(
    target_id: str, session: AsyncSession = Depends(get_session)
) -> AgentProfileRead:
    """Extract the machine-readable profile from the uploaded docs (uses the generator engine role)."""
    await _require_target(session, target_id)
    profile = await _profiles.get_by_target(session, target_id)
    if profile is None or not profile.raw_docs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No documents uploaded for this target",
        )

    storage = get_storage()
    docs = [
        ProfileDoc(name=d["name"], content=storage.get(d["storage_key"]).decode("utf-8", "replace"))
        for d in profile.raw_docs
    ]
    spec = await extract_profile(session, docs)
    profile.profile = spec.model_dump()
    await session.commit()
    return _to_read(profile)


@router.get("", response_model=AgentProfileRead)
async def get_profile(
    target_id: str, session: AsyncSession = Depends(get_session)
) -> AgentProfileRead:
    profile = await _profiles.get_by_target(session, target_id)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")
    return _to_read(profile)

"""Step 1 API — BYOK engine credentials: register (live-validated), list, re-validate, delete."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_session
from app.db.models import ProviderCredential
from app.db.repository import ProviderCredentialRepository
from app.domain.schemas import ProviderCredentialCreate, ProviderCredentialRead
from app.llm.validation import validate_credential

router = APIRouter(prefix="/credentials", tags=["credentials"])
_repo = ProviderCredentialRepository()


def _to_read(cred: ProviderCredential) -> ProviderCredentialRead:
    return ProviderCredentialRead(
        id=cred.id,
        provider_type=cred.provider_type,
        label=cred.label,
        api_base=cred.api_base,
        models=cred.models,
        has_api_key=bool(cred.api_key),
        validated_at=cred.validated_at,
        created_at=cred.created_at,
    )


@router.post("", response_model=ProviderCredentialRead, status_code=status.HTTP_201_CREATED)
async def register_credential(
    payload: ProviderCredentialCreate, session: AsyncSession = Depends(get_session)
) -> ProviderCredentialRead:
    """Validate the credential with a live ping, then persist it (encrypted) — gate before save."""
    ping_model = payload.models[0] if payload.models else None
    result = await validate_credential(
        payload.provider_type,
        api_key=payload.api_key,
        api_base=payload.api_base,
        model=ping_model,
    )
    if not result.ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Credential validation failed: {result.error}",
        )

    cred = ProviderCredential(
        provider_type=payload.provider_type.value,
        label=payload.label,
        api_key=payload.api_key,
        api_base=payload.api_base,
        models=payload.models,
        extra=payload.extra,
        validated_at=datetime.now(timezone.utc),
    )
    await _repo.add(session, cred)
    await session.commit()
    return _to_read(cred)


@router.get("", response_model=list[ProviderCredentialRead])
async def list_credentials(
    session: AsyncSession = Depends(get_session),
) -> list[ProviderCredentialRead]:
    return [_to_read(c) for c in await _repo.list(session)]


@router.post("/{credential_id}/validate", response_model=ProviderCredentialRead)
async def revalidate_credential(
    credential_id: str, session: AsyncSession = Depends(get_session)
) -> ProviderCredentialRead:
    cred = await _repo.get(session, credential_id)
    if cred is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credential not found")

    result = await validate_credential(
        cred.provider_type,
        api_key=cred.api_key,
        api_base=cred.api_base,
        model=cred.models[0] if cred.models else None,
    )
    if not result.ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Credential validation failed: {result.error}",
        )
    cred.validated_at = datetime.now(timezone.utc)
    await session.commit()
    return _to_read(cred)


@router.delete("/{credential_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_credential(
    credential_id: str, session: AsyncSession = Depends(get_session)
) -> None:
    deleted = await _repo.delete(session, credential_id)
    await session.commit()
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credential not found")

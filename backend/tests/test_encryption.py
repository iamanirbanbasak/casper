"""Phase 1 DoD: secrets are encrypted at rest.

Proves (a) the Fernet roundtrip, and (b) that the raw column value stored in the DB is ciphertext
(not the plaintext) yet decrypts transparently through the ORM — on every dialect.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ProviderCredential
from app.security.crypto import decrypt, encrypt, generate_key


def test_fernet_roundtrip() -> None:
    secret = "sk-super-secret-value"
    token = encrypt(secret)
    assert token != secret
    assert decrypt(token) == secret


def test_generate_key_is_usable() -> None:
    from cryptography.fernet import Fernet

    key = generate_key()
    Fernet(key.encode())  # must not raise


async def test_api_key_encrypted_at_rest(db_session: AsyncSession) -> None:
    plaintext = "sk-do-not-store-in-clear"
    cred = ProviderCredential(provider_type="openai", label="secret-cred", api_key=plaintext)
    db_session.add(cred)
    await db_session.commit()

    # Transparent decryption through the ORM.
    fetched = await db_session.get(ProviderCredential, cred.id)
    assert fetched.api_key == plaintext

    # Raw value in the column must be ciphertext, not the plaintext.
    raw = (
        await db_session.execute(
            text("SELECT api_key FROM provider_credentials WHERE id = :id"), {"id": cred.id}
        )
    ).scalar_one()
    assert raw != plaintext
    assert plaintext not in raw
    assert decrypt(raw) == plaintext  # but it is our ciphertext

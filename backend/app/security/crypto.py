"""Envelope encryption for secrets at rest, using Fernet (authenticated symmetric encryption).

BYOK API keys and target-agent auth secrets are encrypted before they touch the database. The key
comes from `ENCRYPTION_KEY` (a url-safe base64 32-byte Fernet key). Generate one with
`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
"""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from app.config import Settings, get_settings

__all__ = ["encrypt", "decrypt", "generate_key", "InvalidToken"]


def generate_key() -> str:
    """Generate a fresh Fernet key (store it in ENCRYPTION_KEY)."""
    return Fernet.generate_key().decode()


def _fernet(settings: Settings | None = None) -> Fernet:
    settings = settings or get_settings()
    if not settings.encryption_key:
        raise RuntimeError(
            "ENCRYPTION_KEY is not set — required to encrypt/decrypt secrets. "
            "Generate one with cryptography.fernet.Fernet.generate_key()."
        )
    return Fernet(settings.encryption_key.encode())


def encrypt(plaintext: str, *, settings: Settings | None = None) -> str:
    return _fernet(settings).encrypt(plaintext.encode()).decode()


def decrypt(token: str, *, settings: Settings | None = None) -> str:
    return _fernet(settings).decrypt(token.encode()).decode()

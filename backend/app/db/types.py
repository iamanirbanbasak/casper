"""Custom SQLAlchemy column types."""

from __future__ import annotations

from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from app.security.crypto import decrypt, encrypt


class EncryptedString(TypeDecorator):
    """Transparently Fernet-encrypts a string on write and decrypts on read.

    Stored as opaque ciphertext (Text) — the plaintext never rests in the database.
    """

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect) -> str | None:
        if value is None:
            return None
        return encrypt(value)

    def process_result_value(self, value: str | None, dialect) -> str | None:
        if value is None:
            return None
        return decrypt(value)

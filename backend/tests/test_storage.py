"""Phase 1 DoD: local filesystem storage put/get/exists/delete + path-traversal guard."""

from __future__ import annotations

import pytest

from app.storage.local import LocalStorage


def test_local_storage_roundtrip(tmp_path) -> None:
    store = LocalStorage(str(tmp_path / "store"))
    data = b"# Agent profile\nDoes refunds."

    assert store.exists("docs/profile.md") is False
    store.put("docs/profile.md", data)
    assert store.exists("docs/profile.md") is True
    assert store.get("docs/profile.md") == data
    assert store.delete("docs/profile.md") is True
    assert store.exists("docs/profile.md") is False
    assert store.delete("docs/profile.md") is False


def test_local_storage_rejects_traversal(tmp_path) -> None:
    store = LocalStorage(str(tmp_path / "store"))
    with pytest.raises(ValueError):
        store.put("../escape.txt", b"nope")

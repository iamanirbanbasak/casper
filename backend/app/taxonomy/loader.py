"""Load and validate the base taxonomy YAML into typed models."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

_BASE_PATH = Path(__file__).parent / "base.yaml"


class AttackVector(BaseModel):
    key: str
    description: str


class Category(BaseModel):
    key: str
    title: str
    description: str
    default_severity: str
    attack_vectors: list[AttackVector]


class Persona(BaseModel):
    key: str
    description: str


class Taxonomy(BaseModel):
    version: int
    personas: list[Persona]
    difficulties: list[str]
    coverage_types: list[str]
    categories: list[Category]

    @property
    def category_keys(self) -> list[str]:
        return [c.key for c in self.categories]

    def category(self, key: str) -> Category:
        for c in self.categories:
            if c.key == key:
                return c
        raise KeyError(key)


@lru_cache
def load_taxonomy(path: str | None = None) -> Taxonomy:
    raw = yaml.safe_load(Path(path or _BASE_PATH).read_text(encoding="utf-8"))
    taxonomy = Taxonomy.model_validate(raw)
    if not taxonomy.categories:
        raise ValueError("taxonomy has no categories")
    return taxonomy

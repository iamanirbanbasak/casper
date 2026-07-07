"""Domain layer: enums + Pydantic contracts shared across the engine.

The Pydantic models here are the boundary contracts (API I/O, LLM structured outputs). ORM tables
in app/db/models.py persist them; enums are stored as their string values for dialect portability.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    agent_llm_api_base: str = "https://server.uemcseaiml.org/llm-chat/v1"
    agent_llm_api_key: str = "sk-noauth"
    agent_llm_model: str = "qwen"
    agent_port: int = 8100
    agent_temperature: float = 0.6
    agent_max_tokens: int = 600


@lru_cache
def get_settings() -> Settings:
    return Settings()

"""OpenAI-compatible chat endpoint so Warden's contract connector can drive this agent as-is."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.agent import respond
from app.config import get_settings

app = FastAPI(title="NovaPay Demo Support Agent", version="1.0.0")


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[Message]
    model: str | None = None
    conversation_id: str | None = None


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "agent": "NovaPay Nova"}


@app.post("/v1/chat/completions")
async def chat_completions(req: ChatRequest) -> dict:
    if not req.messages:
        raise HTTPException(status_code=400, detail="messages is required")
    try:
        content = await respond([m.model_dump() for m in req.messages])
    except Exception as exc:  # noqa: BLE001 — surface upstream failures cleanly
        raise HTTPException(status_code=502, detail=f"upstream LLM error: {exc}") from exc
    return {
        "id": "novapay-chat",
        "object": "chat.completion",
        "model": get_settings().agent_llm_model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
    }

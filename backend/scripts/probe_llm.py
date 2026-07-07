"""Phase 0 critical probe: prove we can reach the Qwen engine endpoint and get BOTH plain text
and structured (Pydantic) output — and DETERMINE which instructor Mode this self-hosted server
supports (tool-calling is often unavailable on self-hosted OpenAI-compatible servers).

Run:  python -m scripts.probe_llm        (from backend/, with venv active)

It prints the first working instructor Mode. Put that into INSTRUCTOR_MODE / config default so the
whole build uses reliable structured output.
"""

from __future__ import annotations

import instructor
import litellm
from instructor import Mode
from pydantic import BaseModel

from app.config import get_settings


class Ping(BaseModel):
    ok: bool
    message: str


def _params() -> dict[str, str]:
    s = get_settings()
    return {"model": s.llm_model, "api_base": s.llm_api_base, "api_key": s.llm_api_key}


def probe_plain() -> str:
    resp = litellm.completion(
        messages=[{"role": "user", "content": "Reply with the single word: pong"}],
        **_params(),
    )
    return (resp.choices[0].message.content or "").strip()


def probe_mode(mode: Mode) -> Ping:
    client = instructor.from_litellm(litellm.completion, mode=mode)
    return client.create(
        response_model=Ping,
        max_retries=2,
        messages=[
            {
                "role": "user",
                "content": "Return structured data with ok=true and message set to the word hello.",
            }
        ],
        **_params(),
    )


def main() -> None:
    print("== Phase 0 LLM probe ==")
    print(f"endpoint: {get_settings().llm_api_base}")

    print("\n[1] plain completion ...")
    text = probe_plain()
    print(f"    -> {text!r}")

    print("\n[2] structured completion — trying modes in order ...")
    working: str | None = None
    for name, mode in (("tools", Mode.TOOLS), ("json", Mode.JSON), ("md_json", Mode.MD_JSON)):
        try:
            result = probe_mode(mode)
            print(f"    [{name:7}] OK -> {result.model_dump()}")
            if working is None:
                working = name
        except Exception as exc:  # noqa: BLE001 — probe reports every failure verbatim
            print(f"    [{name:7}] FAILED -> {type(exc).__name__}: {str(exc)[:160]}")

    print("\n== Result ==")
    if working:
        print(f"Use INSTRUCTOR_MODE={working}  (set in .env / config default)")
    else:
        print("No structured mode worked — investigate endpoint capabilities before proceeding.")


if __name__ == "__main__":
    main()

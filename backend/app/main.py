"""FastAPI application entrypoint. Inngest functions mount here from Phase 8 onward."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import credentials, engine_roles, profiles, report, runs, targets
from app.config import get_settings
from app.orchestration import functions as orchestration_functions

app = FastAPI(title="Crucible API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(credentials.router)
app.include_router(engine_roles.router)
app.include_router(targets.router)
app.include_router(profiles.router)
app.include_router(runs.router)
app.include_router(report.router)

# Mount Inngest's durable-execution endpoints (production path; inline runner covers local/tests).
orchestration_functions.register(app)


@app.get("/health")
async def health() -> dict[str, str]:
    settings = get_settings()
    return {
        "status": "ok",
        "deploy_mode": settings.deploy_mode.value,
        "version": app.version,
    }

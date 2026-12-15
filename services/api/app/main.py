import os
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import router as identity_router
from app.core import router as core_router
from app.workspace import router as workspace_router
from app.agents import router as agents_router
from app.sandbox import router as sandbox_router

allowed_origins = [
    origin.strip()
    for origin in os.environ.get("HUN_ALLOWED_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]

app = FastAPI(
    title="HUN Core API",
    description="Foundation API for the Hypothetical Universe Network.",
    version="0.7.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)
app.include_router(identity_router)
app.include_router(core_router)
app.include_router(workspace_router)
app.include_router(agents_router)
app.include_router(sandbox_router)


@app.get("/health", tags=["system"])
async def health():
    return {
        "status": "ok",
        "service": "hun-api",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/v1/platform", tags=["platform"])
async def platform_info():
    return {
        "name": "HUN",
        "full_name": "Hypothetical Universe Network",
        "version": "0.7.0",
        "spaces": [
            {"id": "open", "name": "HUN Open", "audience": "customers"},
            {
                "id": "closed",
                "name": "HUN Closed",
                "audience": "founder",
                "protection": "founder-session-required",
            },
        ],
        "modules": ["identity", "access-control-policy", "core-task-orchestration", "ai-workspace", "redis-worker-queue", "agent-runtime-identity", "isolated-code-sandbox"],
        "status": "foundation",
    }

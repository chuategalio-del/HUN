from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="HUN Core API",
    description="Foundation API for the Hypothetical Universe Network.",
    version="0.1.0",
)

# Restrict production origins through deployment configuration before launch.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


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
        "version": "0.1.0",
        "spaces": [
            {"id": "open", "name": "HUN Open", "audience": "customers"},
            {"id": "closed", "name": "HUN Closed", "audience": "founder"},
        ],
        "status": "foundation",
    }

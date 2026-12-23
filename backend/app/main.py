"""FastAPI application entrypoint for MARKET EYE modular monolith."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.seed.bootstrap import run_bootstrap


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Validate runtime secrets and ensure DB schema and verified Phase 0/1 seed state exist on startup."""
    get_settings()
    run_bootstrap()
    yield


settings = get_settings()

app = FastAPI(
    title="MARKET EYE Competitive Intelligence API",
    version="1.0.0",
    description="Bahrain & GCC Food Delivery Competitive Intelligence Platform (Full Directive v2 — M01 to M20).",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def showcase_readonly_guard(request: Request, call_next):
    """Block all write HTTP methods except /api/v1/auth/login when SHOWCASE_READONLY=true."""
    active_settings = get_settings()
    if (
        active_settings.showcase_readonly
        and request.method in {"POST", "PUT", "PATCH", "DELETE"}
        and request.url.path != "/api/v1/auth/login"
    ):
        return JSONResponse(status_code=403, content={"detail": "read-only showcase mode"})
    return await call_next(request)


app.include_router(api_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Liveness check reporting active region and compliance mode."""
    cfg = get_settings()
    return {
        "status": "ok",
        "app": cfg.app_name,
        "aws_region": cfg.aws_region,
        "sar_strict_mode": str(cfg.sar_strict_mode).lower(),
        "showcase_readonly": str(cfg.showcase_readonly).lower(),
    }

"""FastAPI application entrypoint."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.routes_research import router as research_router
from app.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.database import init_db

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    settings = get_settings()
    logger.info("Starting AI Business Research & Reporting System (env=%s)", settings.app_env)
    init_db()
    yield
    logger.info("Shutting down AI Business Research & Reporting System")


app = FastAPI(
    title="AI Business Research & Reporting System",
    description="Search -> Extract -> Analyze -> Report agent pipeline with Email/Notion delivery.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(research_router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/health", tags=["system"])
def health_check() -> dict:
    return {"status": "ok"}

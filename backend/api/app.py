"""Backend API - FastAPI Application Factory."""
import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.router import router, set_service
from backend.core.config import get_settings, setup_logging
from backend.core.database import (
    check_database_health,
    close_database,
    create_tables,
    init_database,
)
from backend.services.github_service import GitHubService

logger = logging.getLogger("repomind.api")


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize SQLite database tables on startup and dispose cleanly on shutdown."""
    settings = get_settings()
    setup_logging(settings.log_level)
    logger.info("Starting RepoMind FastAPI backend...")
    try:
        init_database()
        await create_tables()
        logger.info("Database initialized successfully.")
    except Exception as e:
        logger.error("Database initialization failed: %s", e)

    yield

    await close_database()
    logger.info("RepoMind FastAPI backend shut down cleanly.")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="RepoMind API",
        description="AI-Powered GitHub Repository Assistant",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:8501",
            "http://127.0.0.1:8501",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    set_service(GitHubService())
    app.include_router(router, prefix="/api")

    @app.get("/")
    async def root():
        return {
            "name": "RepoMind API",
            "version": "1.0.0",
            "status": "operational",
            "docs": "/docs",
            "health": "/health",
        }

    @app.get("/health")
    async def health_check():
        db_ok = await check_database_health()
        return {
            "status": "healthy" if db_ok else "degraded",
            "database": "connected" if db_ok else "unavailable",
            "llm_provider": settings.llm_provider,
            "llm_model": settings.get_llm_config()["model"],
        }

    return app


if __name__ == "__main__":
    uvicorn.run(
        "backend.api.app:create_app",
        host="127.0.0.1",
        port=8000,
        reload=False,
        factory=True,
    )

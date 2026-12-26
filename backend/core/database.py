"""Backend Core - Database Management."""
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

from sqlalchemy import MetaData, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import declarative_base

from .config import get_settings

engine: Optional[AsyncEngine] = None
async_session_factory: Optional[async_sessionmaker[AsyncSession]] = None
Base = declarative_base()
metadata = MetaData()


class DatabaseConnectionError(Exception):
    """Raised when database connection fails."""


class DatabaseOperationError(Exception):
    """Raised when database operation fails."""


def init_database() -> None:
    """Initialize the async database engine and session factory."""
    global engine, async_session_factory

    settings = get_settings()
    db_url = settings.async_database_url
    connect_args = {"check_same_thread": False} if "sqlite" in db_url else {}

    engine = create_async_engine(
        db_url,
        echo=settings.debug,
        future=True,
        connect_args=connect_args,
    )

    async_session_factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )


async def close_database() -> None:
    """Dispose the database engine cleanly."""
    global engine, async_session_factory
    if engine is not None:
        await engine.dispose()
        engine = None
        async_session_factory = None


def is_database_initialized() -> bool:
    """Return True if the async database engine has been initialized."""
    return engine is not None and async_session_factory is not None


async def check_database_health() -> bool:
    """Run a lightweight connectivity check against SQLite."""
    if not is_database_initialized():
        return False
    try:
        async with get_db_session() as session:
            await session.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


@asynccontextmanager
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session with commit/rollback handling."""
    if async_session_factory is None:
        raise DatabaseConnectionError("Database not initialized")

    session = async_session_factory()
    try:
        yield session
        await session.commit()
    except Exception as e:
        await session.rollback()
        raise DatabaseOperationError(f"Database operation failed: {e}") from e
    finally:
        await session.close()


async def create_tables() -> None:
    """Register all models and create tables if they do not exist."""
    if engine is None:
        raise DatabaseConnectionError("Database not initialized")

    # Ensure model metadata is registered on Base before create_all
    import backend.models.database_models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def drop_tables() -> None:
    """Drop all database tables."""
    if engine is None:
        raise DatabaseConnectionError("Database not initialized")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

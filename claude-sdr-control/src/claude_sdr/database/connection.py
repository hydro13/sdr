"""
Database connection management with connection pooling.

Provides:
- SQLAlchemy engine with connection pool
- Session factory
- Database session context manager
"""

import os
from pathlib import Path
from sqlalchemy import create_engine, event, Engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from typing import Generator

from .models import Base


# Database file location: dev/SDR/data/sdr.db
# Get the project root (3 levels up from this file: src/claude_sdr/database/connection.py)
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
DATABASE_DIR = PROJECT_ROOT / "data"
DATABASE_FILE = DATABASE_DIR / "sdr.db"

# Ensure data directory exists
DATABASE_DIR.mkdir(parents=True, exist_ok=True)

# SQLite connection string
DATABASE_URL = f"sqlite:///{DATABASE_FILE}"

# Create engine with connection pooling
# For SQLite:
# - StaticPool: Single connection reused (good for single-threaded)
# - QueuePool: Multiple connections (better for multi-threaded, but SQLite has limitations)
#
# Using StaticPool for simplicity and SQLite's single-writer constraint
# If we need more concurrency later, we can switch to PostgreSQL
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},  # Allow multi-threading (FastAPI is async)
    poolclass=StaticPool,  # Single connection pool for SQLite
    echo=False,  # Set to True for SQL query debugging
)


# Enable foreign key constraints for SQLite
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_conn, connection_record):
    """Enable foreign key constraints and other SQLite optimizations."""
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")  # Write-Ahead Logging for better concurrency
    cursor.execute("PRAGMA synchronous=NORMAL")  # Balance between safety and performance
    cursor.close()


# Session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def create_session_factory(url: str = DATABASE_URL) -> sessionmaker:
    """
    Session factory with its own connections, for work in other threads.

    SessionLocal shares one connection, so a transaction in another thread
    would mix with the ones of the web server.
    """
    return sessionmaker(bind=create_engine(url, connect_args={"check_same_thread": False}))


def get_db() -> Generator:
    """
    Database session dependency for FastAPI.

    Usage in FastAPI endpoint:
        @app.get("/api/settings")
        async def get_settings(db: Session = Depends(get_db)):
            settings = db.query(Setting).all()
            return settings

    Yields:
        Database session that auto-commits on success and rolls back on error
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_database_info() -> dict:
    """
    Get database information for debugging and monitoring.

    Returns:
        Dict with database file path, size, and connection pool stats
    """
    db_size = DATABASE_FILE.stat().st_size if DATABASE_FILE.exists() else 0

    return {
        "database_url": str(DATABASE_FILE),
        "database_size_bytes": db_size,
        "database_size_mb": round(db_size / (1024 * 1024), 2),
        "database_exists": DATABASE_FILE.exists(),
        "pool_class": engine.pool.__class__.__name__,
    }

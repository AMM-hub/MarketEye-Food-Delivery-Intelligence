"""Database engines and sessions with strict Main vs Custodian enclave isolation."""

from collections.abc import Generator
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def _build_engine(url: str) -> Engine:
    """Create a SQLAlchemy engine handling SQLite concurrency vs PostgreSQL pooling."""
    if url.startswith("sqlite"):
        engine = create_engine(
            url,
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
        future=True,
    )


_settings = get_settings()
main_engine = _build_engine(_settings.database_url)
custodian_engine = _build_engine(_settings.custodian_database_url)

MainSessionLocal = sessionmaker(
    bind=main_engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)
CustodianSessionLocal = sessionmaker(
    bind=custodian_engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Yield main intelligence DB session."""
    db = MainSessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_custodian_db() -> Generator[Session, None, None]:
    """Yield isolated Independent Merchant Custodian DB session."""
    db = CustodianSessionLocal()
    try:
        yield db
    finally:
        db.close()

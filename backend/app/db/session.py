from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


@lru_cache
def get_database_engine() -> Engine:
    """Create the process-wide SQLAlchemy engine with stale-connection protection."""
    settings = get_settings()
    return create_engine(settings.database_url, pool_pre_ping=True, pool_size=5, max_overflow=10)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Provide short-lived SQLAlchemy sessions for transactional application services."""
    return sessionmaker(bind=get_database_engine(), autoflush=False, expire_on_commit=False)


def check_database_connection(database_engine: Engine) -> None:
    """Raise if PostgreSQL cannot execute a minimal readiness query."""
    with database_engine.connect() as connection:
        connection.execute(text("SELECT 1"))

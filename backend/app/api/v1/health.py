from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import check_database_connection, get_database_engine

router = APIRouter(tags=["system"])


@router.get("/health")
async def health_check() -> dict[str, str]:
    """Return the service liveness state."""
    return {"status": "healthy"}


DatabaseEngine = Annotated[Engine, Depends(get_database_engine)]


@router.get("/health/database")
def database_health_check(database_engine: DatabaseEngine) -> dict[str, str]:
    """Report whether the service can reach its configured PostgreSQL database."""
    try:
        check_database_connection(database_engine)
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable.",
        ) from error

    return {"status": "healthy"}

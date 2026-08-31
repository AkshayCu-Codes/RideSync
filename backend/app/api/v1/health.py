from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from starlette.responses import Response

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


@router.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    """Expose Prometheus metrics for monitoring systems."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

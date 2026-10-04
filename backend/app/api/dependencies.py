from functools import lru_cache
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db.session import get_session_factory
from app.realtime.ride_connection_manager import RideConnectionManager
from app.services.ride_service import SqlAlchemyRideService


@lru_cache
def get_ride_service() -> SqlAlchemyRideService:
    """Provide the PostgreSQL-backed ride session service."""
    return SqlAlchemyRideService(get_session_factory())


@lru_cache
def get_ride_connection_manager() -> RideConnectionManager:
    """Provide the process-local WebSocket connection manager."""
    return RideConnectionManager()


participant_bearer_scheme = HTTPBearer(
    auto_error=False,
    description="Participant access token returned when joining a ride.",
)


def get_participant_access_token(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(participant_bearer_scheme)
    ],
) -> str:
    """Require a bearer participant access token on the request."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Participant access token required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials.credentials

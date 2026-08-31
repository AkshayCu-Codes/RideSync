from functools import lru_cache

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

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session, sessionmaker

from app.api.v1.schemas.rides import ParticipantResponse, RideResponse
from app.db.models import ParticipantRecord, RideRecord


class RideNotFoundError(Exception):
    """Raised when a requested ride session does not exist."""


class ParticipantNotFoundError(Exception):
    """Raised when a requested participant does not belong to a ride session."""


class SqlAlchemyRideService:
    """Transactional PostgreSQL-backed ride session service."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def create_ride(self, name: str) -> RideResponse:
        """Create and persist a new ride session."""
        with self._session_factory.begin() as session:
            ride = RideRecord(name=name)
            session.add(ride)
            session.flush()
            session.refresh(ride)
            return RideResponse(
                id=ride.id,
                name=ride.name,
                created_at=self._as_utc(ride.created_at),
            )

    def join_ride(self, ride_id: UUID, display_name: str) -> ParticipantResponse:
        """Persist a participant in an existing ride session."""
        with self._session_factory.begin() as session:
            self._get_ride(session, ride_id)
            participant = ParticipantRecord(ride_id=ride_id, display_name=display_name)
            session.add(participant)
            session.flush()
            session.refresh(participant)
            return ParticipantResponse(
                id=participant.id,
                ride_id=participant.ride_id,
                display_name=participant.display_name,
                joined_at=self._as_utc(participant.joined_at),
            )

    def leave_ride(self, ride_id: UUID, participant_id: UUID) -> None:
        """Remove a participant from an existing ride session."""
        with self._session_factory.begin() as session:
            self._get_ride(session, ride_id)
            participant = session.get(ParticipantRecord, participant_id)
            if participant is None or participant.ride_id != ride_id:
                raise ParticipantNotFoundError
            session.delete(participant)

    def has_participant(self, ride_id: UUID, participant_id: UUID) -> bool:
        """Return whether the participant currently belongs to the ride session."""
        with self._session_factory() as session:
            self._get_ride(session, ride_id)
            participant = session.get(ParticipantRecord, participant_id)
            return participant is not None and participant.ride_id == ride_id

    @staticmethod
    def _get_ride(session: Session, ride_id: UUID) -> RideRecord:
        ride = session.get(RideRecord, ride_id)
        if ride is None:
            raise RideNotFoundError
        return ride

    @staticmethod
    def _as_utc(timestamp: datetime) -> datetime:
        if timestamp.tzinfo is None:
            return timestamp.replace(tzinfo=UTC)
        return timestamp.astimezone(UTC)

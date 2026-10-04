from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session, sessionmaker

from app.api.v1.schemas.rides import JoinedParticipantResponse, RideResponse
from app.core.security import access_token_matches, generate_access_token, hash_access_token
from app.db.models import ParticipantRecord, RideRecord


class RideNotFoundError(Exception):
    """Raised when a requested ride session does not exist."""


class ParticipantNotFoundError(Exception):
    """Raised when a requested participant does not belong to a ride session."""


class ParticipantAuthenticationError(Exception):
    """Raised when a presented access token does not authorise the participant."""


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

    def join_ride(self, ride_id: UUID, display_name: str) -> JoinedParticipantResponse:
        """Persist a participant in an existing ride session and issue their access token."""
        access_token = generate_access_token()
        with self._session_factory.begin() as session:
            self._get_ride(session, ride_id)
            participant = ParticipantRecord(
                ride_id=ride_id,
                display_name=display_name,
                access_token_hash=hash_access_token(access_token),
            )
            session.add(participant)
            session.flush()
            session.refresh(participant)
            return JoinedParticipantResponse(
                id=participant.id,
                ride_id=participant.ride_id,
                display_name=participant.display_name,
                joined_at=self._as_utc(participant.joined_at),
                access_token=access_token,
            )

    def leave_ride(self, ride_id: UUID, participant_id: UUID, access_token: str) -> None:
        """Remove an authenticated participant from an existing ride session."""
        with self._session_factory.begin() as session:
            participant = self._get_authenticated_participant(
                session, ride_id, participant_id, access_token
            )
            session.delete(participant)

    def authenticate_participant(
        self, ride_id: UUID, participant_id: UUID, access_token: str
    ) -> None:
        """Raise unless the access token authorises the participant within the ride session."""
        with self._session_factory() as session:
            self._get_authenticated_participant(session, ride_id, participant_id, access_token)

    def has_participant(self, ride_id: UUID, participant_id: UUID) -> bool:
        """Return whether the participant currently belongs to the ride session."""
        with self._session_factory() as session:
            self._get_ride(session, ride_id)
            participant = session.get(ParticipantRecord, participant_id)
            return participant is not None and participant.ride_id == ride_id

    @classmethod
    def _get_authenticated_participant(
        cls, session: Session, ride_id: UUID, participant_id: UUID, access_token: str
    ) -> ParticipantRecord:
        cls._get_ride(session, ride_id)
        participant = session.get(ParticipantRecord, participant_id)
        if participant is None or participant.ride_id != ride_id:
            raise ParticipantNotFoundError
        if not access_token_matches(access_token, participant.access_token_hash):
            raise ParticipantAuthenticationError
        return participant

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

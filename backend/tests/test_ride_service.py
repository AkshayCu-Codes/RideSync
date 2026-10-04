from uuid import uuid4

import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import hash_access_token
from app.db.models import ParticipantRecord
from app.services.ride_service import (
    ParticipantAuthenticationError,
    ParticipantNotFoundError,
    RideNotFoundError,
    SqlAlchemyRideService,
)


@pytest.fixture
def ride_service(session_factory: sessionmaker[Session]) -> SqlAlchemyRideService:
    return SqlAlchemyRideService(session_factory)


def test_create_ride_returns_a_new_ride(ride_service: SqlAlchemyRideService) -> None:
    ride = ride_service.create_ride("Saturday morning ride")

    assert ride.name == "Saturday morning ride"
    assert ride.id
    assert ride.created_at.tzinfo is not None


def test_join_ride_adds_a_participant(ride_service: SqlAlchemyRideService) -> None:
    ride = ride_service.create_ride("Saturday morning ride")

    participant = ride_service.join_ride(ride.id, "Akshay")

    assert participant.ride_id == ride.id
    assert participant.display_name == "Akshay"
    assert participant.joined_at.tzinfo is not None


def test_joining_a_missing_ride_fails(ride_service: SqlAlchemyRideService) -> None:
    with pytest.raises(RideNotFoundError):
        ride_service.join_ride(uuid4(), "Akshay")


def test_leave_ride_removes_an_existing_participant(ride_service: SqlAlchemyRideService) -> None:
    ride = ride_service.create_ride("Saturday morning ride")
    participant = ride_service.join_ride(ride.id, "Akshay")

    ride_service.leave_ride(ride.id, participant.id, participant.access_token)

    with pytest.raises(ParticipantNotFoundError):
        ride_service.leave_ride(ride.id, participant.id, participant.access_token)


def test_leaving_a_missing_ride_fails(ride_service: SqlAlchemyRideService) -> None:
    with pytest.raises(RideNotFoundError):
        ride_service.leave_ride(uuid4(), uuid4(), "token")


def test_leave_ride_rejects_an_invalid_token(ride_service: SqlAlchemyRideService) -> None:
    ride = ride_service.create_ride("Saturday morning ride")
    participant = ride_service.join_ride(ride.id, "Akshay")

    with pytest.raises(ParticipantAuthenticationError):
        ride_service.leave_ride(ride.id, participant.id, "not-the-token")

    assert ride_service.has_participant(ride.id, participant.id)


def test_join_ride_stores_only_a_hash_of_the_access_token(
    ride_service: SqlAlchemyRideService, session_factory: sessionmaker[Session]
) -> None:
    ride = ride_service.create_ride("Saturday morning ride")

    participant = ride_service.join_ride(ride.id, "Akshay")

    with session_factory() as session:
        record = session.get(ParticipantRecord, participant.id)
    assert record is not None
    assert record.access_token_hash == hash_access_token(participant.access_token)
    assert participant.access_token not in record.access_token_hash


def test_join_ride_issues_unique_access_tokens(ride_service: SqlAlchemyRideService) -> None:
    ride = ride_service.create_ride("Saturday morning ride")

    first = ride_service.join_ride(ride.id, "First rider")
    second = ride_service.join_ride(ride.id, "Second rider")

    assert first.access_token != second.access_token


def test_authenticate_participant_accepts_the_issued_token(
    ride_service: SqlAlchemyRideService,
) -> None:
    ride = ride_service.create_ride("Saturday morning ride")
    participant = ride_service.join_ride(ride.id, "Akshay")

    ride_service.authenticate_participant(ride.id, participant.id, participant.access_token)


def test_authenticate_participant_rejects_an_invalid_token(
    ride_service: SqlAlchemyRideService,
) -> None:
    ride = ride_service.create_ride("Saturday morning ride")
    participant = ride_service.join_ride(ride.id, "Akshay")

    with pytest.raises(ParticipantAuthenticationError):
        ride_service.authenticate_participant(ride.id, participant.id, "not-the-token")


def test_authenticate_participant_rejects_a_participant_from_another_ride(
    ride_service: SqlAlchemyRideService,
) -> None:
    first_ride = ride_service.create_ride("First ride")
    second_ride = ride_service.create_ride("Second ride")
    participant = ride_service.join_ride(first_ride.id, "Akshay")

    with pytest.raises(ParticipantNotFoundError):
        ride_service.authenticate_participant(
            second_ride.id, participant.id, participant.access_token
        )

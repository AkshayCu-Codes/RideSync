from app.db.base import Base
from app.db.models import ParticipantRecord, RideRecord


def test_ride_models_are_registered_with_expected_tables() -> None:
    assert set(Base.metadata.tables) == {"rides", "ride_participants"}
    assert RideRecord.__tablename__ == "rides"
    assert ParticipantRecord.__tablename__ == "ride_participants"


def test_participant_has_a_cascading_ride_foreign_key_and_lookup_index() -> None:
    foreign_key = next(iter(ParticipantRecord.__table__.foreign_keys))

    assert foreign_key.target_fullname == "rides.id"
    assert foreign_key.ondelete == "CASCADE"
    assert {index.name for index in ParticipantRecord.__table__.indexes} == {
        "ix_ride_participants_ride_id"
    }

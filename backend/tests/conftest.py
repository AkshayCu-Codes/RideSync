import pytest
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_ride_service
from app.db.base import Base
from app.main import app
from app.services.ride_service import SqlAlchemyRideService


@pytest.fixture
def session_factory() -> sessionmaker[Session]:
    engine: Engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    yield factory

    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture(autouse=True)
def override_ride_service(session_factory: sessionmaker[Session]) -> None:
    app.dependency_overrides[get_ride_service] = lambda: SqlAlchemyRideService(session_factory)

    yield

    app.dependency_overrides.pop(get_ride_service, None)

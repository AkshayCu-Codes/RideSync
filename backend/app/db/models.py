from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class RideRecord(Base):
    """Persistent representation of a ride session."""

    __tablename__ = "rides"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    participants: Mapped[list["ParticipantRecord"]] = relationship(
        back_populates="ride", cascade="all, delete-orphan", passive_deletes=True
    )


class ParticipantRecord(Base):
    """Persistent representation of a rider participating in a session."""

    __tablename__ = "ride_participants"
    __table_args__ = (Index("ix_ride_participants_ride_id", "ride_id"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    ride_id: Mapped[UUID] = mapped_column(
        ForeignKey("rides.id", ondelete="CASCADE"), nullable=False
    )
    display_name: Mapped[str] = mapped_column(String(50), nullable=False)
    access_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    ride: Mapped[RideRecord] = relationship(back_populates="participants")

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CreateRideRequest(BaseModel):
    """Input required to create a ride session."""

    name: str = Field(min_length=1, max_length=100, examples=["Saturday morning ride"])


class RideResponse(BaseModel):
    """A created ride session returned to API clients."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    created_at: datetime


class JoinRideRequest(BaseModel):
    """Input required for a rider to join a ride session."""

    display_name: str = Field(min_length=1, max_length=50, examples=["Akshay"])


class ParticipantResponse(BaseModel):
    """A participant registered in a ride session."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ride_id: UUID
    display_name: str
    joined_at: datetime


class JoinedParticipantResponse(ParticipantResponse):
    """A newly joined participant together with their one-time access credential."""

    access_token: str = Field(
        description=(
            "Bearer token authorising this participant. It is returned only once and must be "
            "presented to leave the ride or share a live location."
        )
    )


class ShareLocationRequest(BaseModel):
    """A participant location reported over HTTP by a background or native client."""

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy: float | None = Field(default=None, ge=0)


class LeaveRideResponse(BaseModel):
    """Confirmation returned after a participant leaves a ride session."""

    participant_id: UUID
    ride_id: UUID
    status: str = "left"

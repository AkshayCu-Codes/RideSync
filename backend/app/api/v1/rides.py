import asyncio
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import (
    get_participant_access_token,
    get_ride_connection_manager,
    get_ride_service,
)
from app.api.v1.schemas.rides import (
    CreateRideRequest,
    JoinedParticipantResponse,
    JoinRideRequest,
    LeaveRideResponse,
    RideResponse,
    ShareLocationRequest,
)
from app.realtime.protocol import (
    AuthenticateMessage,
    LocationUpdateMessage,
    RideLocationSnapshotMessage,
)
from app.realtime.ride_connection_manager import RideConnectionManager
from app.services.ride_service import (
    ParticipantAuthenticationError,
    ParticipantNotFoundError,
    RideNotFoundError,
    SqlAlchemyRideService,
)

WEBSOCKET_AUTHENTICATION_TIMEOUT_SECONDS = 10

router = APIRouter(prefix="/rides", tags=["rides"])
RideService = Annotated[SqlAlchemyRideService, Depends(get_ride_service)]
RideConnectionManagerDependency = Annotated[
    RideConnectionManager, Depends(get_ride_connection_manager)
]
ParticipantAccessToken = Annotated[str, Depends(get_participant_access_token)]


@router.post("", response_model=RideResponse, status_code=status.HTTP_201_CREATED)
async def create_ride(
    request: CreateRideRequest,
    ride_service: RideService,
) -> RideResponse:
    """Create a new ride session."""
    return await run_in_threadpool(ride_service.create_ride, request.name)


@router.post(
    "/{ride_id}/participants",
    response_model=JoinedParticipantResponse,
    status_code=status.HTTP_201_CREATED,
)
async def join_ride(
    ride_id: UUID,
    request: JoinRideRequest,
    ride_service: RideService,
) -> JoinedParticipantResponse:
    """Add a participant to a ride session and issue their access token."""
    try:
        return await run_in_threadpool(ride_service.join_ride, ride_id, request.display_name)
    except RideNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ride not found.") from error


@router.delete(
    "/{ride_id}/participants/{participant_id}",
    response_model=LeaveRideResponse,
)
async def leave_ride(
    ride_id: UUID,
    participant_id: UUID,
    access_token: ParticipantAccessToken,
    ride_service: RideService,
    connection_manager: RideConnectionManagerDependency,
) -> LeaveRideResponse:
    """Remove the authenticated participant from a ride session."""
    try:
        await run_in_threadpool(ride_service.leave_ride, ride_id, participant_id, access_token)
    except RideNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ride not found.") from error
    except ParticipantNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Participant not found in this ride.",
        ) from error
    except ParticipantAuthenticationError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid participant access token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error

    await connection_manager.disconnect_participant(ride_id, participant_id)
    return LeaveRideResponse(participant_id=participant_id, ride_id=ride_id)


@router.post(
    "/{ride_id}/participants/{participant_id}/locations",
    response_model=RideLocationSnapshotMessage,
)
async def report_location(
    ride_id: UUID,
    participant_id: UUID,
    request: ShareLocationRequest,
    access_token: ParticipantAccessToken,
    ride_service: RideService,
    connection_manager: RideConnectionManagerDependency,
) -> RideLocationSnapshotMessage:
    """Record a location and return the other riders' latest locations.

    Native background services cannot hold a WebSocket open reliably while the device is
    locked, so they report over HTTP and receive the ride snapshot in the same round trip.
    Updates are still broadcast to riders connected over WebSocket.
    """
    try:
        await run_in_threadpool(
            ride_service.authenticate_participant, ride_id, participant_id, access_token
        )
    except RideNotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ride not found.") from error
    except ParticipantNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Participant not found in this ride.",
        ) from error
    except ParticipantAuthenticationError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid participant access token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error

    others = await connection_manager.update_location(
        ride_id=ride_id,
        participant_id=participant_id,
        latitude=request.latitude,
        longitude=request.longitude,
        accuracy=request.accuracy,
    )
    return RideLocationSnapshotMessage(locations=[location.to_message() for location in others])


@router.websocket("/{ride_id}/participants/{participant_id}/location")
async def share_location(
    websocket: WebSocket,
    ride_id: UUID,
    participant_id: UUID,
    ride_service: RideService,
    connection_manager: RideConnectionManagerDependency,
) -> None:
    """Receive a participant's locations and broadcast them within their ride session.

    Browsers cannot attach headers to WebSocket handshakes, and query-string tokens leak into
    access logs, so the participant authenticates with an initial ``auth`` message instead.
    """
    await websocket.accept()
    try:
        payload = await asyncio.wait_for(
            websocket.receive_json(), timeout=WEBSOCKET_AUTHENTICATION_TIMEOUT_SECONDS
        )
        authentication = AuthenticateMessage.model_validate(payload)
        await run_in_threadpool(
            ride_service.authenticate_participant,
            ride_id,
            participant_id,
            authentication.token,
        )
    except WebSocketDisconnect:
        return
    except (
        TimeoutError,
        ValueError,
        RideNotFoundError,
        ParticipantNotFoundError,
        ParticipantAuthenticationError,
    ):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    snapshot = await connection_manager.connect(ride_id, participant_id, websocket)
    await websocket.send_json(
        RideLocationSnapshotMessage(locations=[location.to_message() for location in snapshot]).model_dump(
            mode="json"
        )
    )

    try:
        while True:
            payload = await websocket.receive_json()
            try:
                location = LocationUpdateMessage.model_validate(payload)
            except ValueError:
                await websocket.send_json({"type": "error", "detail": "Invalid location update."})
                continue

            if not await run_in_threadpool(ride_service.has_participant, ride_id, participant_id):
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                return

            await connection_manager.update_location(
                ride_id=ride_id,
                participant_id=participant_id,
                latitude=location.latitude,
                longitude=location.longitude,
                accuracy=location.accuracy,
            )
    except WebSocketDisconnect:
        pass
    finally:
        await connection_manager.disconnect(ride_id, participant_id)

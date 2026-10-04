import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import app


def create_participant(client: TestClient, name: str) -> tuple[str, dict[str, str]]:
    ride = client.post("/api/v1/rides", json={"name": name}).json()
    participant = client.post(
        f"/api/v1/rides/{ride['id']}/participants",
        json={"display_name": name},
    ).json()
    return ride["id"], participant


def location_path(ride_id: str, participant_id: str) -> str:
    return f"/api/v1/rides/{ride_id}/participants/{participant_id}/location"


def test_websocket_broadcasts_location_to_other_ride_participants() -> None:
    with TestClient(app) as client:
        ride_id, first_participant = create_participant(client, "First rider")
        second_participant = client.post(
            f"/api/v1/rides/{ride_id}/participants",
            json={"display_name": "Second rider"},
        ).json()

        with client.websocket_connect(
            location_path(ride_id, first_participant["id"])
        ) as first_socket:
            first_socket.send_json({"type": "auth", "token": first_participant["access_token"]})
            assert first_socket.receive_json() == {"type": "ride.location.snapshot", "locations": []}

            with client.websocket_connect(
                location_path(ride_id, second_participant["id"])
            ) as second_socket:
                second_socket.send_json(
                    {"type": "auth", "token": second_participant["access_token"]}
                )
                assert second_socket.receive_json() == {
                    "type": "ride.location.snapshot",
                    "locations": [],
                }
                first_socket.send_json(
                    {
                        "type": "location.update",
                        "latitude": 53.3498,
                        "longitude": -6.2603,
                        "accuracy": 12.5,
                    }
                )

                message = second_socket.receive_json()

    assert message["type"] == "participant.location"
    assert message["participant_id"] == first_participant["id"]
    assert message["latitude"] == 53.3498
    assert message["longitude"] == -6.2603
    assert message["accuracy"] == 12.5
    assert message["updated_at"]


def test_websocket_rejects_participants_not_in_the_ride() -> None:
    with TestClient(app) as client:
        ride_id, participant = create_participant(client, "First rider")

        with client.websocket_connect(
            location_path(ride_id, "00000000-0000-0000-0000-000000000000")
        ) as websocket:
            websocket.send_json({"type": "auth", "token": participant["access_token"]})

            with pytest.raises(WebSocketDisconnect) as disconnect:
                websocket.receive_json()

    assert disconnect.value.code == 1008


@pytest.mark.parametrize(
    "first_message",
    [
        {"type": "auth", "token": "not-the-participant-token"},
        {"type": "location.update", "latitude": 53.3498, "longitude": -6.2603},
        {"type": "auth"},
    ],
)
def test_websocket_rejects_connections_without_a_valid_token(
    first_message: dict[str, object],
) -> None:
    with TestClient(app) as client:
        ride_id, participant = create_participant(client, "First rider")

        with client.websocket_connect(location_path(ride_id, participant["id"])) as websocket:
            websocket.send_json(first_message)

            with pytest.raises(WebSocketDisconnect) as disconnect:
                websocket.receive_json()

    assert disconnect.value.code == 1008


def test_websocket_rejects_another_participants_token() -> None:
    with TestClient(app) as client:
        ride_id, first_participant = create_participant(client, "First rider")
        second_participant = client.post(
            f"/api/v1/rides/{ride_id}/participants",
            json={"display_name": "Second rider"},
        ).json()

        with client.websocket_connect(
            location_path(ride_id, first_participant["id"])
        ) as websocket:
            websocket.send_json({"type": "auth", "token": second_participant["access_token"]})

            with pytest.raises(WebSocketDisconnect) as disconnect:
                websocket.receive_json()

    assert disconnect.value.code == 1008


def test_websocket_returns_an_error_for_invalid_location_coordinates() -> None:
    with TestClient(app) as client:
        ride_id, participant = create_participant(client, "First rider")

        with client.websocket_connect(location_path(ride_id, participant["id"])) as websocket:
            websocket.send_json({"type": "auth", "token": participant["access_token"]})
            websocket.receive_json()
            websocket.send_json(
                {"type": "location.update", "latitude": 91, "longitude": -6.2603}
            )

            assert websocket.receive_json() == {
                "type": "error",
                "detail": "Invalid location update.",
            }

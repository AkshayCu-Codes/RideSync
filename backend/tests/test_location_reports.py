from fastapi.testclient import TestClient

from app.main import app


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def join(client: TestClient, ride_id: str, name: str) -> dict[str, str]:
    return client.post(
        f"/api/v1/rides/{ride_id}/participants", json={"display_name": name}
    ).json()


def locations_path(participant: dict[str, str]) -> str:
    return f"/api/v1/rides/{participant['ride_id']}/participants/{participant['id']}/locations"


DUBLIN = {"latitude": 53.3498, "longitude": -6.2603, "accuracy": 8.0}
MAYNOOTH = {"latitude": 53.3816, "longitude": -6.5918, "accuracy": 15.0}


def test_reporting_a_location_returns_other_riders_locations() -> None:
    with TestClient(app) as client:
        ride = client.post("/api/v1/rides", json={"name": "Convoy"}).json()
        first = join(client, ride["id"], "First rider")
        second = join(client, ride["id"], "Second rider")

        first_report = client.post(
            locations_path(first), json=DUBLIN, headers=bearer(first["access_token"])
        )
        second_report = client.post(
            locations_path(second), json=MAYNOOTH, headers=bearer(second["access_token"])
        )

    assert first_report.status_code == 200
    assert first_report.json() == {"type": "ride.location.snapshot", "locations": []}
    assert second_report.status_code == 200
    [location] = second_report.json()["locations"]
    assert location["participant_id"] == first["id"]
    assert location["latitude"] == DUBLIN["latitude"]
    assert location["updated_at"]


def test_reported_locations_are_broadcast_to_websocket_riders() -> None:
    with TestClient(app) as client:
        ride = client.post("/api/v1/rides", json={"name": "Convoy"}).json()
        web_rider = join(client, ride["id"], "Web rider")
        native_rider = join(client, ride["id"], "Native rider")

        with client.websocket_connect(
            f"/api/v1/rides/{ride['id']}/participants/{web_rider['id']}/location"
        ) as websocket:
            websocket.send_json({"type": "auth", "token": web_rider["access_token"]})
            websocket.receive_json()

            client.post(
                locations_path(native_rider),
                json=MAYNOOTH,
                headers=bearer(native_rider["access_token"]),
            )
            message = websocket.receive_json()

    assert message["type"] == "participant.location"
    assert message["participant_id"] == native_rider["id"]


def test_reporting_requires_a_valid_token() -> None:
    with TestClient(app) as client:
        ride = client.post("/api/v1/rides", json={"name": "Convoy"}).json()
        first = join(client, ride["id"], "First rider")
        second = join(client, ride["id"], "Second rider")

        missing = client.post(locations_path(first), json=DUBLIN)
        wrong = client.post(
            locations_path(first), json=DUBLIN, headers=bearer(second["access_token"])
        )

    assert missing.status_code == 401
    assert wrong.status_code == 401


def test_reporting_rejects_invalid_coordinates() -> None:
    with TestClient(app) as client:
        ride = client.post("/api/v1/rides", json={"name": "Convoy"}).json()
        rider = join(client, ride["id"], "Rider")

        response = client.post(
            locations_path(rider),
            json={"latitude": 91, "longitude": 0},
            headers=bearer(rider["access_token"]),
        )

    assert response.status_code == 422

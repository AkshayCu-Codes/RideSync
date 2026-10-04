from fastapi.testclient import TestClient

from app.main import app


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_create_ride_returns_created_ride() -> None:
    with TestClient(app) as client:
        response = client.post("/api/v1/rides", json={"name": "Saturday morning ride"})

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Saturday morning ride"
    assert body["id"]
    assert body["created_at"]


def test_join_and_leave_ride() -> None:
    with TestClient(app) as client:
        ride = client.post("/api/v1/rides", json={"name": "Saturday morning ride"}).json()
        joined = client.post(
            f"/api/v1/rides/{ride['id']}/participants",
            json={"display_name": "Akshay"},
        )
        left = client.delete(
            f"/api/v1/rides/{ride['id']}/participants/{joined.json()['id']}",
            headers=bearer(joined.json()["access_token"]),
        )

    assert joined.status_code == 201
    assert joined.json()["ride_id"] == ride["id"]
    assert len(joined.json()["access_token"]) >= 43
    assert left.status_code == 200
    assert left.json() == {
        "participant_id": joined.json()["id"],
        "ride_id": ride["id"],
        "status": "left",
    }


def test_joining_a_missing_ride_returns_not_found() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/rides/00000000-0000-0000-0000-000000000000/participants",
            json={"display_name": "Akshay"},
        )

    assert response.status_code == 404
    assert response.json() == {"detail": "Ride not found."}


def test_leaving_a_missing_participant_returns_not_found() -> None:
    with TestClient(app) as client:
        ride = client.post("/api/v1/rides", json={"name": "Saturday morning ride"}).json()
        response = client.delete(
            f"/api/v1/rides/{ride['id']}/participants/00000000-0000-0000-0000-000000000000",
            headers=bearer("any-token"),
        )

    assert response.status_code == 404
    assert response.json() == {"detail": "Participant not found in this ride."}


def test_create_ride_rejects_an_empty_name() -> None:
    with TestClient(app) as client:
        response = client.post("/api/v1/rides", json={"name": ""})

    assert response.status_code == 422


def test_leaving_without_an_access_token_is_unauthorized() -> None:
    with TestClient(app) as client:
        ride = client.post("/api/v1/rides", json={"name": "Saturday morning ride"}).json()
        participant = client.post(
            f"/api/v1/rides/{ride['id']}/participants",
            json={"display_name": "Akshay"},
        ).json()
        response = client.delete(f"/api/v1/rides/{ride['id']}/participants/{participant['id']}")

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.json() == {"detail": "Participant access token required."}


def test_participants_cannot_remove_other_participants() -> None:
    with TestClient(app) as client:
        ride = client.post("/api/v1/rides", json={"name": "Saturday morning ride"}).json()
        first = client.post(
            f"/api/v1/rides/{ride['id']}/participants",
            json={"display_name": "First rider"},
        ).json()
        second = client.post(
            f"/api/v1/rides/{ride['id']}/participants",
            json={"display_name": "Second rider"},
        ).json()
        rejected = client.delete(
            f"/api/v1/rides/{ride['id']}/participants/{first['id']}",
            headers=bearer(second["access_token"]),
        )
        own_leave = client.delete(
            f"/api/v1/rides/{ride['id']}/participants/{first['id']}",
            headers=bearer(first["access_token"]),
        )

    assert rejected.status_code == 401
    assert rejected.json() == {"detail": "Invalid participant access token."}
    assert own_leave.status_code == 200

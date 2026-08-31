from fastapi.testclient import TestClient

from app.main import app


def test_health_response_includes_generated_request_id() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.headers["x-request-id"]


def test_health_response_preserves_a_valid_client_request_id() -> None:
    with TestClient(app) as client:
        response = client.get("/health", headers={"X-Request-ID": "test-request-123"})

    assert response.headers["x-request-id"] == "test-request-123"


def test_metrics_expose_low_cardinality_health_route_labels() -> None:
    with TestClient(app) as client:
        client.get("/health")
        response = client.get("/metrics")

    assert response.status_code == 200
    assert "ridesync_http_requests_total" in response.text
    assert 'path="/health"' in response.text

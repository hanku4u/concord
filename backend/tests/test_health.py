"""Status-only health endpoints (ADR 0020 O7b; `06` P35)."""

from fastapi.testclient import TestClient

from concord.app import create_app


def test_liveness_and_readiness_return_only_a_status() -> None:
    client = TestClient(create_app())
    for path in ("/api/v1/health/live", "/api/v1/health/ready"):
        response = client.get(path)
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


def test_no_runtime_schema_or_docs_route() -> None:
    client = TestClient(create_app())
    for path in ("/openapi.json", "/docs", "/redoc", "/api/v1/openapi.json"):
        assert client.get(path).status_code == 404

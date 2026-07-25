from fastapi.testclient import TestClient

from app.config import settings
from app.main import app


def test_disabled_when_secret_empty():
    # Default test env has no APP_BACKEND_SECRET — middleware should be a no-op
    assert settings.app_backend_secret == ""
    client = TestClient(app)
    # Hitting a real endpoint without the header should reach the route handler
    r = client.post("/auth/login", json={"email": "nobody@nowhere.com", "password": "p"})
    assert r.status_code != 401 or r.json().get("detail") != "Invalid or missing app secret"


def test_missing_header_rejected(monkeypatch):
    monkeypatch.setattr(settings, "app_backend_secret", "topsecret")
    client = TestClient(app)
    r = client.post("/auth/login", json={"email": "x@y.com", "password": "p"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Invalid or missing app secret"


def test_wrong_header_rejected(monkeypatch):
    monkeypatch.setattr(settings, "app_backend_secret", "topsecret")
    client = TestClient(app)
    r = client.post(
        "/auth/login",
        json={"email": "x@y.com", "password": "p"},
        headers={"X-App-Backend": "wrong"},
    )
    assert r.status_code == 401
    assert r.json()["detail"] == "Invalid or missing app secret"


def test_correct_header_passes_through(monkeypatch):
    monkeypatch.setattr(settings, "app_backend_secret", "topsecret")
    client = TestClient(app)
    r = client.post(
        "/auth/login",
        json={"email": "nobody@nowhere.com", "password": "p"},
        headers={"X-App-Backend": "topsecret"},
    )
    # Reaches handler; would 404 because user doesn't exist, not 401 from middleware
    assert r.status_code != 401 or r.json().get("detail") != "Invalid or missing app secret"


def test_openapi_path_open(monkeypatch):
    monkeypatch.setattr(settings, "app_backend_secret", "topsecret")
    client = TestClient(app)
    assert client.get("/openapi.json").status_code == 200

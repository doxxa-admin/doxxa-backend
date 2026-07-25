import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, Session, create_engine, select
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.dependencies.db import get_session
from app.models.user.user import User, UserFlags  # noqa: F401
from app.models.auth.token import Token  # noqa: F401
from app.models.onboarding.onboarding import Onboarding  # noqa: F401


@pytest.fixture(autouse=True)
def _disable_app_secret_by_default(monkeypatch):
    """Tests do not exercise the X-App-Backend header by default.

    Individual tests (see `test_app_secret.py`) can re-enable enforcement
    by overriding `settings.app_backend_secret` via their own monkeypatch.
    """
    monkeypatch.setattr(settings, "app_backend_secret", "")


@pytest.fixture(name="engine", scope="function")
def fixture_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    yield engine
    SQLModel.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture(name="session", scope="function")
def fixture_session(engine):
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client", scope="function")
def fixture_client(session):
    def _override_get_session():
        yield session

    app.dependency_overrides[get_session] = _override_get_session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture(name="register_payload")
def fixture_register_payload():
    return {
        "email": "test@example.com",
        "firstname": "John",
        "lastname": "Doe",
        "password": "securepassword123",
    }


@pytest.fixture(name="registered_user")
def fixture_registered_user(client, session, register_payload):
    """Run the full signup flow: onboarding -> validate-otp(signup) -> register."""

    # 1. Onboarding
    onb_response = client.post("/auth/onboard/initial", json=register_payload)
    assert onb_response.status_code == 201, onb_response.text

    # 2. Validate signup OTP (reads OTP directly from DB since we can't receive the email)
    signup_token = session.exec(
        select(Token)
        .where(Token.userEmail == register_payload["email"])
        .where(Token.tokenType == "signup")
    ).first()
    otp_response = client.post("/auth/validate-otp", json={
        "email": register_payload["email"],
        "otp_code": signup_token.otpCode,
        "token_type": "signup",
    })
    assert otp_response.status_code == 200, otp_response.text

    # 3. Register (transfer Onboarding -> User)
    reg_response = client.post("/auth/register", json={"email": register_payload["email"]})
    assert reg_response.status_code == 201, reg_response.text
    body = reg_response.json()

    return {
        "email": register_payload["email"],
        "password": register_payload["password"],
        "token": body["token"],
        "data": body["data"],
    }

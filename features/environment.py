from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, Session, create_engine
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.dependencies.db import get_session

# Behave scenarios do not exercise the X-App-Backend header
settings.app_backend_secret = ""
from app.models.user.user import User, UserFlags  # noqa: F401
from app.models.auth.token import Token  # noqa: F401
from app.models.onboarding.onboarding import Onboarding  # noqa: F401


def before_scenario(context, scenario):
    context.engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(context.engine)
    context.session = Session(context.engine)

    def override_get_session():
        with Session(context.engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    context.client = TestClient(app)


def after_scenario(context, scenario):
    context.session.close()
    SQLModel.metadata.drop_all(context.engine)
    context.engine.dispose()
    app.dependency_overrides.clear()

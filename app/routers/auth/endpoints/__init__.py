"""Importing this package registers all /auth route handlers."""

from app.routers.auth.endpoints import signup, login, password, session  # noqa: F401

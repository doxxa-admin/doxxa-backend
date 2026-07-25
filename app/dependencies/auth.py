from fastapi import Depends, HTTPException, Request
from sqlmodel import Session, select

from app.config import settings
from app.dependencies.db import get_session
from app.models.auth import Token
from app.models.user import User
from app.models.onboarding import Onboarding
from app.routers.auth.helpers import onboarding_expired, soft_delete_onboarding


def _extract_token(request: Request, cookie_name: str | None) -> str | None:
    """Read an opaque token from `cookie_name` first, then fall back to `Authorization: Bearer ...`.

    Pass `cookie_name=None` for token types that are never carried in cookies
    (e.g. one-shot password-reset tokens), so an unrelated session cookie doesn't
    short-circuit the Bearer header lookup.
    """
    if cookie_name:
        cookie_value = request.cookies.get(cookie_name)
        if cookie_value:
            return cookie_value

    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip() or None

    return None


def require_auth_token(token_type: str):
    """Dependency factory: validates a session token of the given type and returns the User."""

    # Only the long-lived "auth" token rides in the session cookie; other token
    # types (forgot-password, etc.) are bearer-only.
    cookie_name = settings.session_cookie_name if token_type == "auth" else None

    def _resolver(
        request: Request,
        db_session: Session = Depends(get_session),
    ) -> User:
        token_value = _extract_token(request, cookie_name)
        if not token_value:
            raise HTTPException(status_code=401, detail="Not authenticated")

        token = db_session.exec(
            select(Token)
            .where(Token.token == token_value)
            .where(Token.tokenType == token_type)
        ).first()

        if not token or not token.isValid:
            raise HTTPException(status_code=401, detail="Invalid or expired token")

        user = db_session.exec(
            select(User).where(User.email == token.userEmail)
        ).first()
        if not user:
            raise HTTPException(status_code=401, detail="Invalid or expired token")

        return user

    return _resolver


def require_onboarding_token():
    """Dependency factory: validates an onboarding token and returns the Onboarding row."""

    def _resolver(
        request: Request,
        db_session: Session = Depends(get_session),
    ) -> Onboarding:
        token_value = _extract_token(request, settings.onboarding_cookie_name)
        if not token_value:
            raise HTTPException(status_code=401, detail="Not authenticated")

        token = db_session.exec(
            select(Token)
            .where(Token.token == token_value)
            .where(Token.tokenType == "signup")
        ).first()

        if not token or not token.isValid:
            raise HTTPException(status_code=401, detail="Invalid or expired token")

        onboarding = db_session.exec(
                select(Onboarding)
                .where(Onboarding.email == token.userEmail)
                .where(Onboarding.isDeletedAt == None)  # noqa: E711
                .order_by(Onboarding.createdAt.desc())
            ).first()

        if not onboarding:
            raise HTTPException(status_code=401, detail="Invalid or expired token")

        if onboarding_expired(onboarding):
            soft_delete_onboarding(db_session, onboarding)
            raise HTTPException(status_code=401, detail="Invalid or expired token")

        return onboarding

    return _resolver
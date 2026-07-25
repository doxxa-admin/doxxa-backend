"""Session inspection and termination endpoints.

These complete the cookie-based auth surface: the SPA reads `/auth/me` on load
to decide where to route the user, and calls `/auth/logout` to end a session.
"""

from fastapi import Depends, Request, Response
from sqlmodel import Session, select

from app.config import settings
from app.dependencies.db import get_session
from app.models.auth import Token
from app.models.onboarding import Onboarding
from app.models.user import User
from app.routers.auth import router
from app.routers.auth.cookies import (
    clear_onboarding_cookie,
    clear_session_cookie,
)
from app.routers.auth.helpers import onboarding_expired, soft_delete_onboarding


def _user_summary(user: User, is_tutor: bool) -> dict:
    return {
        "email": user.email,
        "firstname": user.firstname,
        "lastname": user.lastname,
        "phoneNumber": user.phoneNumber,
        "profileImageUrl": user.profileImageUrl,
        "isTutor": is_tutor,
    }


def _onboarding_summary(onboarding: Onboarding) -> dict:
    return {
        "email": onboarding.email,
        "firstname": onboarding.firstname,
        "lastname": onboarding.lastname,
        "isTutor": onboarding.isTutor,
        "isEmailVerified": onboarding.isEmailVerified,
    }


def _resolve_user(request: Request, db_session: Session) -> User | None:
    token_value = request.cookies.get(settings.session_cookie_name)
    if not token_value:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.lower().startswith("bearer "):
            token_value = auth_header[7:].strip() or None
    if not token_value:
        return None

    token = db_session.exec(
        select(Token)
        .where(Token.token == token_value)
        .where(Token.tokenType == "auth")
    ).first()
    if not token or not token.isValid:
        return None

    return db_session.exec(select(User).where(User.email == token.userEmail)).first()


def _resolve_onboarding(request: Request, db_session: Session) -> Onboarding | None:
    token_value = request.cookies.get(settings.onboarding_cookie_name)
    if not token_value:
        return None

    token = db_session.exec(
        select(Token)
        .where(Token.token == token_value)
        .where(Token.tokenType == "signup")
    ).first()
    if not token or not token.isValid:
        return None

    onboarding = db_session.exec(
        select(Onboarding)
        .where(Onboarding.email == token.userEmail)
        .where(Onboarding.isDeletedAt == None)  # noqa: E711
        .order_by(Onboarding.createdAt.desc())
    ).first()
    if not onboarding:
        return None

    if onboarding_expired(onboarding):
        soft_delete_onboarding(db_session, onboarding)
        db_session.commit()
        return None

    return onboarding


@router.get("/me", status_code=200)
def get_session_state(
    request: Request,
    db_session: Session = Depends(get_session),
):
    """Return current session state.

    Both `user` and `onboarding` may be present, null, or one of each — the
    frontend uses these two flags to decide route placement.
    """
    user = _resolve_user(request, db_session)
    onboarding = _resolve_onboarding(request, db_session) if not user else None

    is_tutor = bool(user.flags.isTutor) if user and user.flags else False

    return {
        "user": _user_summary(user, is_tutor) if user else None,
        "onboarding": _onboarding_summary(onboarding) if onboarding else None,
    }


@router.post("/logout", status_code=204)
def logout(response: Response):
    """Clear both auth cookies. Idempotent."""
    clear_session_cookie(response)
    clear_onboarding_cookie(response)
    return Response(status_code=204)

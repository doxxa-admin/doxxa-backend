"""Helpers for setting and clearing the session and onboarding cookies.

Centralised here so all auth endpoints share the same attributes (httpOnly,
SameSite, domain, etc.) and the configuration is environment-driven via
`app.config.settings`.
"""

from fastapi import Response

from app.config import settings


def _set_cookie(response: Response, name: str, value: str, max_age: int) -> None:
    response.set_cookie(
        key=name,
        value=value,
        max_age=max_age,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        domain=settings.cookie_domain,
        path="/",
    )


def _clear_cookie(response: Response, name: str) -> None:
    # Domain + path must match the original Set-Cookie for the browser to drop it.
    response.delete_cookie(
        key=name,
        path="/",
        domain=settings.cookie_domain,
    )


def set_session_cookie(response: Response, token: str) -> None:
    _set_cookie(response, settings.session_cookie_name, token, settings.session_cookie_max_age)


def set_onboarding_cookie(response: Response, token: str) -> None:
    _set_cookie(response, settings.onboarding_cookie_name, token, settings.onboarding_cookie_max_age)


def clear_session_cookie(response: Response) -> None:
    _clear_cookie(response, settings.session_cookie_name)


def clear_onboarding_cookie(response: Response) -> None:
    _clear_cookie(response, settings.onboarding_cookie_name)

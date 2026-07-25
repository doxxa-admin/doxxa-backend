import os
import logging
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _parse_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass
class Settings:
    database_url: str = field(default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///./test.db"))
    secret_key: str = field(default_factory=lambda: os.getenv("SECRET_KEY", "secret"))
    algorithm: str = field(default_factory=lambda: os.getenv("ALGORITHM", "HS256"))
    access_token_expire_minutes: int = field(default_factory=lambda: int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")))
    stripe_api_key: str = field(default_factory=lambda: os.getenv("STRIPE_API_KEY", ""))
    stripe_webhook_secret: str = field(default_factory=lambda: os.getenv("STRIPE_WEBHOOK_SECRET", ""))
    # Empty disables the X-App-Backend middleware. Default empty for the SPA-direct architecture.
    app_backend_secret: str = field(default_factory=lambda: os.getenv("APP_BACKEND_SECRET", ""))

    # --- Cookies ---
    session_cookie_name: str = "doxxa_session"
    onboarding_cookie_name: str = "doxxa_onboarding"
    cookie_secure: bool = field(default_factory=lambda: os.getenv("COOKIE_SECURE", "false").lower() == "true")
    # Set e.g. ".doxxa.com" in prod; leave unset locally so cookies bind to host.
    cookie_domain: str | None = field(default_factory=lambda: os.getenv("COOKIE_DOMAIN") or None)
    cookie_samesite: str = field(default_factory=lambda: os.getenv("COOKIE_SAMESITE", "lax"))
    session_cookie_max_age: int = field(default_factory=lambda: int(os.getenv("SESSION_COOKIE_MAX_AGE", str(60 * 60 * 24 * 30))))
    onboarding_cookie_max_age: int = field(default_factory=lambda: int(os.getenv("ONBOARDING_COOKIE_MAX_AGE", str(60 * 60 * 24 * 7))))

    # --- CORS ---
    cors_allow_origins: list[str] = field(
        default_factory=lambda: _parse_csv(
            os.getenv(
                "CORS_ALLOW_ORIGINS",
                "http://localhost:5173,http://localhost:3000",
            )
        )
    )


settings = Settings()

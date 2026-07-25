import secrets
from datetime import datetime, timezone

from sqlmodel import SQLModel, Field

class Token(SQLModel, table=True):
    """ Saves token record, saves otp validation info as well as validity. """

    __tablename__ = "token"

    id: int | None = Field(default=None, primary_key=True)
    token: str = Field(default_factory=lambda: secrets.token_urlsafe(32), unique=True, index=True)
    userHasCompletedOnboarding: bool = Field(default=False)
    isValid: bool = Field(default=True)
    createdAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    otpCode: str = Field(default_factory=lambda: f"{secrets.randbelow(100000):05d}")
    tokenType: str = Field(default="auth")
    userEmail: str = Field(index=True)
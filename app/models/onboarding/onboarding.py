from datetime import datetime, timezone

from sqlmodel import SQLModel, Field


class Onboarding(SQLModel, table=True):
    """Temporary record for users going through email-verification before they are transferred to the User table."""

    __tablename__ = "onboarding"

    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(index=True)
    firstname: str = Field(max_length=50)
    lastname: str = Field(max_length=50)
    password: str = Field()
    phoneNumber: str | None = Field(default=None, max_length=14)
    profileImageUrl: str | None = None
    onboardingSourceUrl: str | None = None
    isTutor: bool = Field(default=False)
    isEmailVerified: bool = Field(default=False)
    isDeletedAt: datetime | None = Field(default=None, index=True)
    createdAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

from datetime import datetime, timedelta, timezone

from sqlmodel import Session, select

from app.models.auth import Token
from app.models.onboarding import Onboarding
from app.models.user import User, UserFlags


ONBOARDING_FRESHNESS_WINDOW = timedelta(days=7)


def onboarding_expired(onboarding: Onboarding) -> bool:
    """Whether the onboarding record has aged out of the freshness window."""
    age = datetime.now(timezone.utc) - onboarding.createdAt.replace(tzinfo=timezone.utc)
    return age >= ONBOARDING_FRESHNESS_WINDOW


def soft_delete_onboarding(db_session: Session, onboarding: Onboarding) -> None:
    """Soft-delete an onboarding row and invalidate its signup tokens.

    Sets `isDeletedAt` on the onboarding row and `isValid = False` on every signup-type
    token issued for the email. The row is preserved for audit. Caller commits.
    """
    onboarding.isDeletedAt = datetime.now(timezone.utc)
    db_session.add(onboarding)

    tokens = db_session.exec(
        select(Token)
        .where(Token.userEmail == onboarding.email)
        .where(Token.tokenType == "signup")
        .where(Token.isValid == True)  # noqa: E712
    ).all()
    for t in tokens:
        t.isValid = False
        db_session.add(t)


def transfer_onboarding_to_user(db_session: Session, onboarding: Onboarding) -> User:
    """Move a verified onboarding row into the users table; soft-delete the onboarding row.

    Invariant: once a row exists in `user`, the matching `onboarding` row is soft-deleted
    (so active onboarding lookups will not find it).
    Caller is responsible for committing the session.
    """
    user = User(
        email=onboarding.email,
        firstname=onboarding.firstname,
        lastname=onboarding.lastname,
        password=onboarding.password,
        phoneNumber=onboarding.phoneNumber,
        profileImageUrl=onboarding.profileImageUrl,
        flags=UserFlags(userEmail=onboarding.email),
    )
    db_session.add(user)
    soft_delete_onboarding(db_session, onboarding)
    return user

def get_next_onboarding_step(onboardingSourceUrl: str):
    # based on onboarding source url, maybe if from tutor page or add we dont show selection
    # or if from sub type selection then we show page to pay for sub
    pass
from fastapi import Depends, HTTPException, Response
from sqlmodel import Session, select

from app.dependencies.db import get_session
from app.dependencies.auth import require_onboarding_token
from app.models.auth import Token
from app.models.onboarding import Onboarding
from app.models.user import User
from app.routers.auth import router
from app.routers.auth.cookies import (
    clear_onboarding_cookie,
    set_onboarding_cookie,
    set_session_cookie,
)
from app.routers.auth.helpers import (
    onboarding_expired,
    soft_delete_onboarding,
    transfer_onboarding_to_user,
)
from app.routers.auth.schemas import (
    EmailRequest,
    MessageResponse,
    OnboardingCreate,
    OnboardingResponse,
    OTPRequest,
    UserResponseModel,
    ValidateOTPResponse,
)
from app.util import pwd_context


@router.post("/onboard/initial", response_model=OnboardingResponse, status_code=201)
def create_onboarding(
    payload: OnboardingCreate,
    response: Response,
    db_session: Session = Depends(get_session),
):
    """Start signup: store user data in the onboarding table and issue a signup OTP.

    If an onboarding record already exists for this email (and no User exists yet), wipe it and
    recreate with fresh data + a new OTP.
    """

    if db_session.exec(select(User).where(User.email == payload.email)).first():
        raise HTTPException(status_code=409, detail="User already exists")

    existing = db_session.exec(
        select(Onboarding)
        .where(Onboarding.email == payload.email)
        .where(Onboarding.isDeletedAt == None)  # noqa: E711
    ).first()

    if existing:
        soft_delete_onboarding(db_session, existing)

    onboarding = Onboarding(
        **payload.model_dump(exclude={"password"}),
        password=pwd_context.hash(payload.password),
    )
    db_session.add(onboarding)

    token = Token(userEmail=payload.email, tokenType="signup")
    db_session.add(token)
    db_session.commit()

    # TODO: email token.otpCode to payload.email

    set_onboarding_cookie(response, token.token)
    return {"email": onboarding.email, "token": token.token}


@router.post("/onboard/isTutor", response_model=MessageResponse, status_code=201)
def set_tutor_on_onboarding(
    onboarding: Onboarding = Depends(require_onboarding_token()),
    db_session: Session = Depends(get_session),
):
    """Store if user is a tutor also"""

    onboarding.isTutor = True

    db_session.add(onboarding)
    db_session.commit()

    return {"message": "Tutor status updated"}


@router.post("/register", response_model=UserResponseModel, status_code=201)
def register(
    payload: EmailRequest,
    response: Response,
    db_session: Session = Depends(get_session),
):
    """Transfer a verified onboarding row into the users table and issue an auth token."""

    onboarding = db_session.exec(
        select(Onboarding)
        .where(Onboarding.email == payload.email)
        .where(Onboarding.isDeletedAt == None)  # noqa: E711
    ).first()

    if onboarding and onboarding_expired(onboarding):
        # Stale: soft-delete so the user can re-onboard from scratch
        soft_delete_onboarding(db_session, onboarding)
        db_session.commit()
        onboarding = None

    if not onboarding:
        raise HTTPException(status_code=404, detail="Onboarding record not found")

    if not onboarding.isEmailVerified:
        raise HTTPException(status_code=403, detail="Email not verified")

    if db_session.exec(select(User).where(User.email == payload.email)).first():
        raise HTTPException(status_code=409, detail="User already exists")

    user = transfer_onboarding_to_user(db_session, onboarding)

    token = Token(userEmail=payload.email, tokenType="auth")
    db_session.add(token)
    db_session.commit()
    db_session.refresh(user)

    set_session_cookie(response, token.token)
    clear_onboarding_cookie(response)
    return {
        "data": user,
        "token": token.token,
    }


@router.post("/validate-otp", response_model=ValidateOTPResponse, status_code=200)
def validate_otp(
    payload: OTPRequest,
    db_session: Session = Depends(get_session),
):
    """Validate an OTP. Behavior branches on token_type."""

    # Identity check: onboarding for signup, user for forgot-password
    if payload.token_type == "signup":
        owner = db_session.exec(
            select(Onboarding)
            .where(Onboarding.email == payload.email)
            .where(Onboarding.isDeletedAt == None)  # noqa: E711
        ).first()
        if not owner:
            raise HTTPException(status_code=404, detail="Onboarding record not found")
    else:
        owner = db_session.exec(
            select(User).where(User.email == payload.email)
        ).first()
        if not owner:
            raise HTTPException(status_code=404, detail="User does not exist")

    token = db_session.exec(
        select(Token)
        .where(Token.userEmail == payload.email)
        .where(Token.tokenType == payload.token_type)
        .where(Token.isValid == True)  # noqa: E712
        .order_by(Token.createdAt.desc())
    ).first()

    if not token:
        raise HTTPException(status_code=404, detail="No OTP requested")

    if token.otpCode != payload.otp_code:
        raise HTTPException(status_code=401, detail="Invalid code")

    if payload.token_type == "signup":
        owner.isEmailVerified = True
        token.isValid = False
        db_session.add_all([owner, token])
        db_session.commit()
        return {"message": "Email verified", "token": None}

    # forgot-password: return the reset token for the client to use with /update-password
    return {"message": "OTP valid", "token": token.token}

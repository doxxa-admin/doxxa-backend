from fastapi import Depends, HTTPException
from sqlmodel import Session, select

from app.dependencies.auth import require_auth_token
from app.dependencies.db import get_session
from app.models.auth import Token
from app.models.user import User
from app.routers.auth import router
from app.routers.auth.schemas import (
    EmailRequest,
    MessageResponse,
    UpdatePasswordRequest,
)
from app.util import pwd_context


@router.post("/forgot-password", response_model=MessageResponse, status_code=200)
def forgot_password(
    payload: EmailRequest,
    db_session: Session = Depends(get_session),
):
    existing_user = db_session.exec(
        select(User).where(User.email == payload.email)
    ).first()

    if not existing_user:
        raise HTTPException(status_code=404, detail="User does not exist")

    token = Token(userEmail=payload.email, tokenType="forgot-password")
    db_session.add(token)
    db_session.commit()

    # TODO: send token.otpCode via email/SMS to existing_user.email

    return {"message": "OTP sent"}


@router.post("/update-password", response_model=MessageResponse, status_code=200)
def update_password(
    payload: UpdatePasswordRequest,
    user: User = Depends(require_auth_token("forgot-password")),
    db_session: Session = Depends(get_session),
):
    user.password = pwd_context.hash(payload.password)
    db_session.add(user)

    # Invalidate all outstanding forgot-password tokens for this user
    outstanding = db_session.exec(
        select(Token)
        .where(Token.userEmail == user.email)
        .where(Token.tokenType == "forgot-password")
        .where(Token.isValid == True)  # noqa: E712
    ).all()
    for t in outstanding:
        t.isValid = False
        db_session.add(t)

    db_session.commit()

    return {"message": "Password updated"}

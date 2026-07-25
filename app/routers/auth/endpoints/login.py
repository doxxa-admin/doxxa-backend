from fastapi import Depends, HTTPException, Response
from sqlmodel import Session, select

from app.dependencies.db import get_session
from app.models.auth import Token
from app.models.onboarding import Onboarding
from app.models.user import User
from app.routers.auth import router
from app.routers.auth.cookies import (
    clear_onboarding_cookie,
    set_session_cookie,
)
from app.routers.auth.helpers import (
    onboarding_expired,
    soft_delete_onboarding,
    transfer_onboarding_to_user,
)
from app.routers.auth.schemas import UserLogin, UserResponseModel
from app.util import pwd_context


@router.post("/login", response_model=UserResponseModel, status_code=200)
def login(
    payload: UserLogin,
    response: Response,
    db_session: Session = Depends(get_session),
):
    existing_user = db_session.exec(
        select(User).where(User.email == payload.email)
    ).first()

    # If not in user table, fall back to a verified onboarding row and transfer it
    if not existing_user:
        onboarding = db_session.exec(
            select(Onboarding)
            .where(Onboarding.email == payload.email)
            .where(Onboarding.isDeletedAt == None)  # noqa: E711
        ).first()

        if not onboarding:
            raise HTTPException(status_code=404, detail="User does not exist")

        if onboarding_expired(onboarding):
            soft_delete_onboarding(db_session, onboarding)
            db_session.commit()
            raise HTTPException(status_code=404, detail="User does not exist")

        if not onboarding.isEmailVerified:
            raise HTTPException(status_code=403, detail="Email not verified")

        if not pwd_context.verify(payload.password, onboarding.password):
            raise HTTPException(status_code=401, detail="Password is incorrect")

        existing_user = transfer_onboarding_to_user(db_session, onboarding)
    else:
        if not pwd_context.verify(payload.password, existing_user.password):
            raise HTTPException(status_code=401, detail="Password is incorrect")

    token = Token(userEmail=payload.email, tokenType="auth")
    db_session.add(token)
    db_session.commit()
    db_session.refresh(existing_user)

    set_session_cookie(response, token.token)
    clear_onboarding_cookie(response)
    return {
        "data": existing_user.model_dump(exclude={"password"}),
        "token": token.token,
    }

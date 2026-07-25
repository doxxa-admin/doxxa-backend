from typing import Literal

from sqlmodel import SQLModel


class UserModel(SQLModel):
    id: int | None
    email: str
    firstname: str
    lastname: str
    phoneNumber: str | None = None
    profileImageUrl: str | None = None


class UserResponseModel(SQLModel):
    data: UserModel
    token: str


class OnboardingCreate(SQLModel):
    email: str
    firstname: str
    lastname: str
    password: str
    phoneNumber: str | None = None
    profileImageUrl: str | None = None
    onboardingSourceUrl: str | None = None


class OnboardingResponse(SQLModel):
    email: str
    token: str


class UserLogin(SQLModel):
    email: str
    password: str


class MessageResponse(SQLModel):
    message: str


class TokenResponse(SQLModel):
    token: str


class ValidateOTPResponse(SQLModel):
    message: str
    token: str | None = None


class EmailRequest(SQLModel):
    email: str


class OTPRequest(SQLModel):
    email: str
    otp_code: str
    token_type: Literal["signup", "forgot-password"]


class UpdatePasswordRequest(SQLModel):
    password: str

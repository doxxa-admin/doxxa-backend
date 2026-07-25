import re

from behave import given, when, then
from sqlmodel import select

from app.models.user.user import User, UserFlags
from app.models.auth.token import Token
from app.models.onboarding.onboarding import Onboarding


ONBOARDING_URL = "/auth/onboard/initial"


@given("the system is ready")
def step_system_ready(context):
    assert context.client is not None


@given('an onboarding record exists for email "{email}"')
def step_onboarding_exists(context, email):
    payload = {
        "email": email,
        "firstname": "Existing",
        "lastname": "User",
        "password": "existingpass",
    }
    response = context.client.post(ONBOARDING_URL, json=payload)
    assert response.status_code == 201, response.text


@when('I onboard with email "{email}", firstname "{firstname}", lastname "{lastname}", and password "{password}"')
def step_onboard(context, email, firstname, lastname, password):
    payload = {
        "email": email,
        "firstname": firstname,
        "lastname": lastname,
        "password": password,
    }
    context.response = context.client.post(ONBOARDING_URL, json=payload)
    context.last_email = email
    context.last_password = password


@when("I onboard with missing email")
def step_onboard_missing_email(context):
    payload = {
        "firstname": "John",
        "lastname": "Doe",
        "password": "somepass",
    }
    context.response = context.client.post(ONBOARDING_URL, json=payload)


@then("I should receive a {status_code:d} status code")
def step_check_status_code(context, status_code):
    assert context.response.status_code == status_code, (
        f"Expected {status_code}, got {context.response.status_code}: {context.response.text}"
    )


@then('the response should contain email "{email}"')
def step_check_response_email(context, email):
    data = context.response.json()
    assert data.get("email") == email


@then("the response should contain a token string")
def step_check_token_in_response(context):
    data = context.response.json()
    assert "token" in data
    assert isinstance(data["token"], str)
    assert len(data["token"]) > 0


@then("the onboarding password should be hashed in the database")
def step_check_password_hashed(context):
    row = context.session.exec(
        select(Onboarding).where(Onboarding.email == context.last_email)
    ).first()
    assert row is not None
    assert row.password != context.last_password
    assert row.password.startswith("$2b$")


@then('the error detail should be "{detail}"')
def step_check_error_detail(context, detail):
    data = context.response.json()
    assert data["detail"] == detail


@then('the onboarding firstname should be "{firstname}" for email "{email}"')
def step_check_onboarding_firstname(context, firstname, email):
    row = context.session.exec(
        select(Onboarding)
        .where(Onboarding.email == email)
        .where(Onboarding.isDeletedAt == None)  # noqa: E711
    ).first()
    assert row is not None
    assert row.firstname == firstname


@then('no user should exist for email "{email}"')
def step_no_user(context, email):
    user = context.session.exec(select(User).where(User.email == email)).first()
    assert user is None


@then('no user flags should exist for email "{email}"')
def step_no_user_flags(context, email):
    flags = context.session.exec(select(UserFlags).where(UserFlags.userEmail == email)).first()
    assert flags is None


@then('a signup token should exist for email "{email}"')
def step_check_signup_token(context, email):
    token = context.session.exec(
        select(Token).where(
            Token.userEmail == email,
            Token.tokenType == "signup",
        )
    ).first()
    assert token is not None
    context.last_token = token


@then("the token should have a 5-digit OTP code")
def step_check_otp(context):
    assert context.last_token.otpCode is not None
    assert len(context.last_token.otpCode) == 5
    assert re.match(r"^\d{5}$", context.last_token.otpCode)

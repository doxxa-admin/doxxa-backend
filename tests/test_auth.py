from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models.user.user import User, UserFlags
from app.models.auth.token import Token
from app.models.onboarding.onboarding import Onboarding


# ---------------------------------------------------------------------------
# Onboarding (step 1: /auth/onboard/initial)
# ---------------------------------------------------------------------------

class TestOnboarding:
    ONBOARDING_URL = "/auth/onboard/initial"
    VALID_PAYLOAD = {
        "email": "test@example.com",
        "firstname": "John",
        "lastname": "Doe",
        "password": "securepassword123",
    }

    def test_onboarding_success(self, client: TestClient):
        response = client.post(self.ONBOARDING_URL, json=self.VALID_PAYLOAD)
        assert response.status_code == 201
        body = response.json()
        assert body["email"] == "test@example.com"
        assert isinstance(body["token"], str) and len(body["token"]) > 0

    def test_onboarding_creates_row_in_db(self, client: TestClient, session: Session):
        client.post(self.ONBOARDING_URL, json=self.VALID_PAYLOAD)

        row = session.exec(
            select(Onboarding).where(Onboarding.email == "test@example.com")
        ).first()
        assert row is not None
        assert row.firstname == "John"
        assert row.isEmailVerified is False

    def test_onboarding_does_not_create_user(self, client: TestClient, session: Session):
        client.post(self.ONBOARDING_URL, json=self.VALID_PAYLOAD)

        user = session.exec(
            select(User).where(User.email == "test@example.com")
        ).first()
        assert user is None

    def test_onboarding_does_not_create_user_flags(self, client: TestClient, session: Session):
        client.post(self.ONBOARDING_URL, json=self.VALID_PAYLOAD)

        flags = session.exec(
            select(UserFlags).where(UserFlags.userEmail == "test@example.com")
        ).first()
        assert flags is None

    def test_onboarding_creates_signup_token(self, client: TestClient, session: Session):
        client.post(self.ONBOARDING_URL, json=self.VALID_PAYLOAD)

        token = session.exec(
            select(Token).where(Token.userEmail == "test@example.com")
        ).first()
        assert token is not None
        assert token.tokenType == "signup"
        assert token.isValid is True
        assert len(token.otpCode) == 5

    def test_onboarding_hashes_password(self, client: TestClient, session: Session):
        client.post(self.ONBOARDING_URL, json=self.VALID_PAYLOAD)

        row = session.exec(
            select(Onboarding).where(Onboarding.email == "test@example.com")
        ).first()
        assert row.password != "securepassword123"
        assert row.password.startswith("$2b$")

    def test_onboarding_recreates_existing_onboarding(self, client: TestClient, session: Session):
        client.post(self.ONBOARDING_URL, json=self.VALID_PAYLOAD)

        first_token = session.exec(
            select(Token)
            .where(Token.userEmail == self.VALID_PAYLOAD["email"])
            .where(Token.tokenType == "signup")
        ).first()
        first_token_str = first_token.token

        # Re-onboarding with updated firstname should succeed and replace the active row
        updated = {**self.VALID_PAYLOAD, "firstname": "Updated"}
        response = client.post(self.ONBOARDING_URL, json=updated)
        assert response.status_code == 201

        # Old row is soft-deleted, new active row has updated firstname
        active_rows = session.exec(
            select(Onboarding)
            .where(Onboarding.email == self.VALID_PAYLOAD["email"])
            .where(Onboarding.isDeletedAt == None)  # noqa: E711
        ).all()
        assert len(active_rows) == 1
        assert active_rows[0].firstname == "Updated"

        # Total rows: one tombstone + one active
        total_rows = session.exec(
            select(Onboarding).where(Onboarding.email == self.VALID_PAYLOAD["email"])
        ).all()
        assert len(total_rows) == 2

        # Old signup token invalidated; a new valid one issued
        valid_tokens = session.exec(
            select(Token)
            .where(Token.userEmail == self.VALID_PAYLOAD["email"])
            .where(Token.tokenType == "signup")
            .where(Token.isValid == True)  # noqa: E712
        ).all()
        assert len(valid_tokens) == 1
        assert valid_tokens[0].token != first_token_str

    def test_onboarding_rejects_when_user_already_exists(self, registered_user, client: TestClient):
        # registered_user fixture has already transferred to the User table
        response = client.post(self.ONBOARDING_URL, json={
            "email": registered_user["email"],
            "firstname": "Another",
            "lastname": "Person",
            "password": "whatever123",
        })
        assert response.status_code == 409
        assert response.json()["detail"] == "User already exists"

    def test_onboarding_missing_email(self, client: TestClient):
        payload = {k: v for k, v in self.VALID_PAYLOAD.items() if k != "email"}
        response = client.post(self.ONBOARDING_URL, json=payload)
        assert response.status_code == 422

    def test_onboarding_missing_password(self, client: TestClient):
        payload = {k: v for k, v in self.VALID_PAYLOAD.items() if k != "password"}
        response = client.post(self.ONBOARDING_URL, json=payload)
        assert response.status_code == 422

    def test_onboarding_missing_firstname(self, client: TestClient):
        payload = {k: v for k, v in self.VALID_PAYLOAD.items() if k != "firstname"}
        response = client.post(self.ONBOARDING_URL, json=payload)
        assert response.status_code == 422

    def test_onboarding_optional_fields(self, client: TestClient):
        payload = {
            **self.VALID_PAYLOAD,
            "phoneNumber": "+2348012345678",
            "profileImageUrl": "https://example.com/img.jpg",
        }
        response = client.post(self.ONBOARDING_URL, json=payload)
        assert response.status_code == 201


# ---------------------------------------------------------------------------
# Register (step 3: /auth/register — transfer Onboarding -> User)
# ---------------------------------------------------------------------------

class TestRegister:
    ONBOARDING_URL = "/auth/onboard/initial"
    VALIDATE_URL = "/auth/validate-otp"
    REGISTER_URL = "/auth/register"
    PAYLOAD = {
        "email": "new@example.com",
        "firstname": "New",
        "lastname": "User",
        "password": "newpass123",
    }

    def _onboard(self, client):
        client.post(self.ONBOARDING_URL, json=self.PAYLOAD)

    def _verify(self, client, session):
        token = session.exec(
            select(Token)
            .where(Token.userEmail == self.PAYLOAD["email"])
            .where(Token.tokenType == "signup")
        ).first()
        client.post(self.VALIDATE_URL, json={
            "email": self.PAYLOAD["email"],
            "otp_code": token.otpCode,
            "token_type": "signup",
        })

    def test_register_without_onboarding_returns_404(self, client: TestClient):
        response = client.post(self.REGISTER_URL, json={"email": "ghost@example.com"})
        assert response.status_code == 404
        assert response.json()["detail"] == "Onboarding record not found"

    def test_register_without_email_verified_returns_403(self, client: TestClient):
        self._onboard(client)
        response = client.post(self.REGISTER_URL, json={"email": self.PAYLOAD["email"]})
        assert response.status_code == 403
        assert response.json()["detail"] == "Email not verified"

    def test_register_success_transfers_user(self, client: TestClient, session: Session):
        self._onboard(client)
        self._verify(client, session)

        response = client.post(self.REGISTER_URL, json={"email": self.PAYLOAD["email"]})
        assert response.status_code == 201

        body = response.json()
        assert body["data"]["email"] == self.PAYLOAD["email"]
        assert body["data"]["firstname"] == "New"
        assert isinstance(body["token"], str)

    def test_register_creates_user_and_flags(self, client: TestClient, session: Session):
        self._onboard(client)
        self._verify(client, session)
        client.post(self.REGISTER_URL, json={"email": self.PAYLOAD["email"]})

        user = session.exec(
            select(User).where(User.email == self.PAYLOAD["email"])
        ).first()
        assert user is not None
        assert user.firstname == "New"

        flags = session.exec(
            select(UserFlags).where(UserFlags.userEmail == self.PAYLOAD["email"])
        ).first()
        assert flags is not None
        assert flags.isTutor is False

    def test_register_soft_deletes_onboarding_row(self, client: TestClient, session: Session):
        self._onboard(client)
        self._verify(client, session)
        client.post(self.REGISTER_URL, json={"email": self.PAYLOAD["email"]})

        row = session.exec(
            select(Onboarding).where(Onboarding.email == self.PAYLOAD["email"])
        ).first()
        assert row is not None
        assert row.isDeletedAt is not None

        # Active lookup should now return nothing
        active = session.exec(
            select(Onboarding)
            .where(Onboarding.email == self.PAYLOAD["email"])
            .where(Onboarding.isDeletedAt == None)  # noqa: E711
        ).first()
        assert active is None

    def test_register_issues_auth_token(self, client: TestClient, session: Session):
        self._onboard(client)
        self._verify(client, session)
        response = client.post(self.REGISTER_URL, json={"email": self.PAYLOAD["email"]})
        returned_token = response.json()["token"]

        token = session.exec(
            select(Token).where(Token.token == returned_token)
        ).first()
        assert token is not None
        assert token.tokenType == "auth"

    def test_register_preserves_password_hash(self, client: TestClient, session: Session):
        self._onboard(client)
        self._verify(client, session)
        client.post(self.REGISTER_URL, json={"email": self.PAYLOAD["email"]})

        user = session.exec(
            select(User).where(User.email == self.PAYLOAD["email"])
        ).first()
        assert user.password.startswith("$2b$")

    def test_register_second_call_returns_404(self, client: TestClient, session: Session):
        self._onboard(client)
        self._verify(client, session)
        client.post(self.REGISTER_URL, json={"email": self.PAYLOAD["email"]})

        # Onboarding row is now gone
        response = client.post(self.REGISTER_URL, json={"email": self.PAYLOAD["email"]})
        assert response.status_code == 404

    def test_register_missing_email(self, client: TestClient):
        response = client.post(self.REGISTER_URL, json={})
        assert response.status_code == 422

    def test_register_expired_onboarding_is_soft_deleted_and_404(self, client: TestClient, session: Session):
        from datetime import datetime, timedelta, timezone
        self._onboard(client)
        self._verify(client, session)

        # Backdate the onboarding row past the freshness window
        row = session.exec(
            select(Onboarding).where(Onboarding.email == self.PAYLOAD["email"])
        ).first()
        row.createdAt = datetime.now(timezone.utc) - timedelta(days=8)
        session.add(row)
        session.commit()

        response = client.post(self.REGISTER_URL, json={"email": self.PAYLOAD["email"]})
        assert response.status_code == 404
        assert response.json()["detail"] == "Onboarding record not found"

        # Row preserved but tombstoned; signup tokens invalidated
        session.expire_all()
        row = session.exec(
            select(Onboarding).where(Onboarding.email == self.PAYLOAD["email"])
        ).first()
        assert row is not None
        assert row.isDeletedAt is not None

        valid_tokens = session.exec(
            select(Token)
            .where(Token.userEmail == self.PAYLOAD["email"])
            .where(Token.tokenType == "signup")
            .where(Token.isValid == True)  # noqa: E712
        ).all()
        assert valid_tokens == []


# ---------------------------------------------------------------------------
# Fixture sanity checks
# ---------------------------------------------------------------------------

class TestPostRegistration:
    """Tests that depend on a pre-registered user via the `registered_user` fixture."""

    def test_registered_user_exists_in_db(self, registered_user, session: Session):
        user = session.exec(
            select(User).where(User.email == registered_user["email"])
        ).first()
        assert user is not None

    def test_registered_user_has_auth_token(self, registered_user, session: Session):
        token = session.exec(
            select(Token)
            .where(Token.userEmail == registered_user["email"])
            .where(Token.tokenType == "auth")
        ).first()
        assert token is not None
        assert token.token == registered_user["token"]

    def test_registered_user_onboarding_row_soft_deleted(self, registered_user, session: Session):
        row = session.exec(
            select(Onboarding).where(Onboarding.email == registered_user["email"])
        ).first()
        assert row is not None
        assert row.isDeletedAt is not None


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------

class TestLogin:
    LOGIN_URL = "/auth/login"

    def test_login_success_200(self, registered_user, client: TestClient):
        payload = {
            "email": registered_user["email"],
            "password": registered_user["password"],
        }
        response = client.post(self.LOGIN_URL, json=payload)
        assert response.status_code == 200

        body = response.json()
        assert "data" in body and "token" in body
        assert body["data"]["email"] == registered_user["email"]
        assert body["data"]["firstname"] == registered_user["data"]["firstname"]
        assert "password" not in body["data"]
        assert isinstance(body["token"], str)
        assert len(body["token"]) > 20
        assert body["token"] != registered_user["token"]

    def test_login_fail_404(self, registered_user, client: TestClient):
        response = client.post(self.LOGIN_URL, json={
            "email": "user_does_not_exist@email.com",
            "password": registered_user["password"],
        })
        assert response.status_code == 404

    def test_login_fail_401(self, registered_user, client: TestClient):
        response = client.post(self.LOGIN_URL, json={
            "email": registered_user["email"],
            "password": "Invalid password",
        })
        assert response.status_code == 401


class TestLoginFromOnboarding:
    """Login should transfer a verified onboarding row into the user table if /register was never called."""

    ONBOARDING_URL = "/auth/onboard/initial"
    VALIDATE_URL = "/auth/validate-otp"
    LOGIN_URL = "/auth/login"
    PAYLOAD = {
        "email": "skipreg@example.com",
        "firstname": "Skip",
        "lastname": "Reg",
        "password": "skippass123",
    }

    def _onboard(self, client):
        client.post(self.ONBOARDING_URL, json=self.PAYLOAD)

    def _verify(self, client, session):
        token = session.exec(
            select(Token)
            .where(Token.userEmail == self.PAYLOAD["email"])
            .where(Token.tokenType == "signup")
        ).first()
        client.post(self.VALIDATE_URL, json={
            "email": self.PAYLOAD["email"],
            "otp_code": token.otpCode,
            "token_type": "signup",
        })

    def test_login_transfers_verified_onboarding(self, client: TestClient, session: Session):
        self._onboard(client)
        self._verify(client, session)

        response = client.post(self.LOGIN_URL, json={
            "email": self.PAYLOAD["email"],
            "password": self.PAYLOAD["password"],
        })
        assert response.status_code == 200
        body = response.json()
        assert body["data"]["email"] == self.PAYLOAD["email"]
        assert body["data"]["firstname"] == "Skip"

    def test_login_from_onboarding_creates_user(self, client: TestClient, session: Session):
        self._onboard(client)
        self._verify(client, session)
        client.post(self.LOGIN_URL, json={
            "email": self.PAYLOAD["email"],
            "password": self.PAYLOAD["password"],
        })

        user = session.exec(
            select(User).where(User.email == self.PAYLOAD["email"])
        ).first()
        assert user is not None

    def test_login_from_onboarding_soft_deletes_onboarding_row(self, client: TestClient, session: Session):
        self._onboard(client)
        self._verify(client, session)
        client.post(self.LOGIN_URL, json={
            "email": self.PAYLOAD["email"],
            "password": self.PAYLOAD["password"],
        })

        row = session.exec(
            select(Onboarding).where(Onboarding.email == self.PAYLOAD["email"])
        ).first()
        assert row is not None
        assert row.isDeletedAt is not None

    def test_login_from_onboarding_unverified_rejected(self, client: TestClient):
        self._onboard(client)
        # No OTP validation — email still unverified
        response = client.post(self.LOGIN_URL, json={
            "email": self.PAYLOAD["email"],
            "password": self.PAYLOAD["password"],
        })
        assert response.status_code == 403
        assert response.json()["detail"] == "Email not verified"

    def test_login_from_onboarding_wrong_password(self, client: TestClient, session: Session):
        self._onboard(client)
        self._verify(client, session)
        response = client.post(self.LOGIN_URL, json={
            "email": self.PAYLOAD["email"],
            "password": "wrongpassword",
        })
        assert response.status_code == 401

    def test_login_expired_onboarding_is_soft_deleted_and_404(self, client: TestClient, session: Session):
        from datetime import datetime, timedelta, timezone
        self._onboard(client)
        self._verify(client, session)

        row = session.exec(
            select(Onboarding).where(Onboarding.email == self.PAYLOAD["email"])
        ).first()
        row.createdAt = datetime.now(timezone.utc) - timedelta(days=8)
        session.add(row)
        session.commit()

        response = client.post(self.LOGIN_URL, json={
            "email": self.PAYLOAD["email"],
            "password": self.PAYLOAD["password"],
        })
        assert response.status_code == 404
        assert response.json()["detail"] == "User does not exist"

        # Row preserved but tombstoned; signup tokens invalidated
        session.expire_all()
        row = session.exec(
            select(Onboarding).where(Onboarding.email == self.PAYLOAD["email"])
        ).first()
        assert row is not None
        assert row.isDeletedAt is not None

        valid_tokens = session.exec(
            select(Token)
            .where(Token.userEmail == self.PAYLOAD["email"])
            .where(Token.tokenType == "signup")
            .where(Token.isValid == True)  # noqa: E712
        ).all()
        assert valid_tokens == []


# ---------------------------------------------------------------------------
# Forgot password
# ---------------------------------------------------------------------------

class TestForgotPassword:
    FORGOT_URL = "/auth/forgot-password"

    def test_forgot_password_success(self, registered_user, client: TestClient):
        response = client.post(self.FORGOT_URL, json={"email": registered_user["email"]})
        assert response.status_code == 200
        assert response.json() == {"message": "OTP sent"}

    def test_forgot_password_creates_token(self, registered_user, client: TestClient, session: Session):
        client.post(self.FORGOT_URL, json={"email": registered_user["email"]})

        token = session.exec(
            select(Token)
            .where(Token.userEmail == registered_user["email"])
            .where(Token.tokenType == "forgot-password")
        ).first()
        assert token is not None
        assert len(token.otpCode) == 5
        assert token.isValid is True

    def test_forgot_password_unknown_email(self, client: TestClient):
        response = client.post(self.FORGOT_URL, json={"email": "ghost@example.com"})
        assert response.status_code == 404
        assert response.json()["detail"] == "User does not exist"

    def test_forgot_password_does_not_leak_otp(self, registered_user, client: TestClient):
        response = client.post(self.FORGOT_URL, json={"email": registered_user["email"]})
        body = response.json()
        assert "otpCode" not in body
        assert "token" not in body
        assert "data" not in body

    def test_forgot_password_missing_email(self, client: TestClient):
        response = client.post(self.FORGOT_URL, json={})
        assert response.status_code == 422


# ---------------------------------------------------------------------------
# Validate OTP
# ---------------------------------------------------------------------------

class TestValidateOTP:
    FORGOT_URL = "/auth/forgot-password"
    VALIDATE_URL = "/auth/validate-otp"

    def _request_otp(self, client, session, email):
        client.post(self.FORGOT_URL, json={"email": email})
        return session.exec(
            select(Token)
            .where(Token.userEmail == email)
            .where(Token.tokenType == "forgot-password")
        ).first()

    def test_validate_otp_forgot_password_success(self, registered_user, client: TestClient, session: Session):
        token = self._request_otp(client, session, registered_user["email"])

        response = client.post(self.VALIDATE_URL, json={
            "email": registered_user["email"],
            "otp_code": token.otpCode,
            "token_type": "forgot-password",
        })
        assert response.status_code == 200

        body = response.json()
        assert body["token"] == token.token

    def test_validate_otp_signup_success(self, client: TestClient, session: Session):
        client.post("/auth/onboard/initial", json={
            "email": "signup@example.com",
            "firstname": "Sig",
            "lastname": "Nup",
            "password": "pw123",
        })
        token = session.exec(
            select(Token)
            .where(Token.userEmail == "signup@example.com")
            .where(Token.tokenType == "signup")
        ).first()

        response = client.post(self.VALIDATE_URL, json={
            "email": "signup@example.com",
            "otp_code": token.otpCode,
            "token_type": "signup",
        })
        assert response.status_code == 200
        assert response.json()["message"] == "Email verified"

        row = session.exec(
            select(Onboarding).where(Onboarding.email == "signup@example.com")
        ).first()
        assert row.isEmailVerified is True

    def test_validate_otp_signup_invalidates_token(self, client: TestClient, session: Session):
        client.post("/auth/onboard/initial", json={
            "email": "signup@example.com",
            "firstname": "Sig",
            "lastname": "Nup",
            "password": "pw123",
        })
        token = session.exec(
            select(Token)
            .where(Token.userEmail == "signup@example.com")
            .where(Token.tokenType == "signup")
        ).first()
        otp = token.otpCode

        client.post(self.VALIDATE_URL, json={
            "email": "signup@example.com",
            "otp_code": otp,
            "token_type": "signup",
        })
        # Second attempt should fail — token invalidated
        response = client.post(self.VALIDATE_URL, json={
            "email": "signup@example.com",
            "otp_code": otp,
            "token_type": "signup",
        })
        assert response.status_code == 404

    def test_validate_otp_wrong_code(self, registered_user, client: TestClient, session: Session):
        self._request_otp(client, session, registered_user["email"])

        response = client.post(self.VALIDATE_URL, json={
            "email": registered_user["email"],
            "otp_code": "00000",
            "token_type": "forgot-password",
        })
        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid code"

    def test_validate_otp_unknown_user_forgot_password(self, client: TestClient):
        response = client.post(self.VALIDATE_URL, json={
            "email": "ghost@example.com",
            "otp_code": "12345",
            "token_type": "forgot-password",
        })
        assert response.status_code == 404

    def test_validate_otp_unknown_email_signup(self, client: TestClient):
        response = client.post(self.VALIDATE_URL, json={
            "email": "ghost@example.com",
            "otp_code": "12345",
            "token_type": "signup",
        })
        assert response.status_code == 404

    def test_validate_otp_missing_fields(self, client: TestClient):
        response = client.post(self.VALIDATE_URL, json={"email": "a@b.com"})
        assert response.status_code == 422

    def test_validate_otp_invalid_token_type(self, client: TestClient):
        response = client.post(self.VALIDATE_URL, json={
            "email": "a@b.com",
            "otp_code": "12345",
            "token_type": "not-a-real-type",
        })
        assert response.status_code == 422


# ---------------------------------------------------------------------------
# Update password
# ---------------------------------------------------------------------------

class TestUpdatePassword:
    FORGOT_URL = "/auth/forgot-password"
    VALIDATE_URL = "/auth/validate-otp"
    UPDATE_URL = "/auth/update-password"
    LOGIN_URL = "/auth/login"

    def _get_reset_token(self, client, session, email):
        client.post(self.FORGOT_URL, json={"email": email})
        otp_token = session.exec(
            select(Token)
            .where(Token.userEmail == email)
            .where(Token.tokenType == "forgot-password")
        ).first()
        response = client.post(self.VALIDATE_URL, json={
            "email": email,
            "otp_code": otp_token.otpCode,
            "token_type": "forgot-password",
        })
        return response.json()["token"]

    @staticmethod
    def _auth(token: str):
        return {"Authorization": f"Bearer {token}"}

    def test_update_password_success(self, registered_user, client: TestClient, session: Session):
        reset_token = self._get_reset_token(client, session, registered_user["email"])

        response = client.post(
            self.UPDATE_URL,
            json={"password": "newSecurePass123"},
            headers=self._auth(reset_token),
        )
        assert response.status_code == 200
        assert response.json() == {"message": "Password updated"}

    def test_update_password_allows_login_with_new_password(
        self, registered_user, client: TestClient, session: Session
    ):
        reset_token = self._get_reset_token(client, session, registered_user["email"])

        client.post(
            self.UPDATE_URL,
            json={"password": "newSecurePass123"},
            headers=self._auth(reset_token),
        )

        old_login = client.post(self.LOGIN_URL, json={
            "email": registered_user["email"],
            "password": registered_user["password"],
        })
        assert old_login.status_code == 401

        new_login = client.post(self.LOGIN_URL, json={
            "email": registered_user["email"],
            "password": "newSecurePass123",
        })
        assert new_login.status_code == 200

    def test_update_password_invalidates_token(
        self, registered_user, client: TestClient, session: Session
    ):
        reset_token = self._get_reset_token(client, session, registered_user["email"])

        client.post(
            self.UPDATE_URL,
            json={"password": "newSecurePass123"},
            headers=self._auth(reset_token),
        )
        response = client.post(
            self.UPDATE_URL,
            json={"password": "anotherPass456"},
            headers=self._auth(reset_token),
        )
        assert response.status_code == 401

    def test_update_password_invalid_token(self, registered_user, client: TestClient):
        response = client.post(
            self.UPDATE_URL,
            json={"password": "whatever123"},
            headers=self._auth("not-a-real-token"),
        )
        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid or expired token"

    def test_update_password_rejects_non_reset_token(self, registered_user, client: TestClient):
        response = client.post(
            self.UPDATE_URL,
            json={"password": "whatever123"},
            headers=self._auth(registered_user["token"]),
        )
        assert response.status_code == 401

    def test_update_password_missing_auth_header(self, client: TestClient):
        response = client.post(self.UPDATE_URL, json={"password": "newpass123"})
        assert response.status_code == 401

    def test_update_password_missing_password(self, registered_user, client: TestClient, session: Session):
        reset_token = self._get_reset_token(client, session, registered_user["email"])
        response = client.post(self.UPDATE_URL, json={}, headers=self._auth(reset_token))
        assert response.status_code == 422

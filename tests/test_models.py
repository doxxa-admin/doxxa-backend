import re

from sqlmodel import Session

from app.models.user.user import User, UserFlags
from app.models.auth.token import Token
from app.models.onboarding.onboarding import Onboarding


class TestUserModel:
    def test_create_user(self, session: Session):
        user = User(
            email="test@example.com",
            firstname="John",
            lastname="Doe",
            password="hashedpwd",
        )
        session.add(user)
        session.commit()
        session.refresh(user)

        db_user = session.get(User, user.id)
        assert db_user is not None
        assert db_user.email == "test@example.com"
        assert db_user.firstname == "John"

    def test_user_optional_fields(self, session: Session):
        user = User(
            email="test2@example.com",
            firstname="Jane",
            lastname="Doe",
            password="hashedpwd",
        )
        session.add(user)
        session.commit()
        session.refresh(user)

        assert user.phoneNumber is None
        assert user.profileImageUrl is None


class TestUserFlagsModel:
    def test_create_user_flags(self, session: Session):
        user = User(
            email="test@example.com",
            firstname="John",
            lastname="Doe",
            password="hashedpwd",
        )
        session.add(user)
        session.commit()

        flags = UserFlags(userEmail="test@example.com")
        session.add(flags)
        session.commit()
        session.refresh(flags)

        assert flags.id is not None
        assert flags.isTutor is False
        assert flags.isPhoneNumberVerified is False
        assert flags.isCreatedAt is not None
        assert flags.lastSeenAt is not None

    def test_flags_defaults(self, session: Session):
        user = User(
            email="test@example.com",
            firstname="John",
            lastname="Doe",
            password="hashedpwd",
        )
        session.add(user)
        session.commit()

        flags = UserFlags(userEmail="test@example.com")
        session.add(flags)
        session.commit()
        session.refresh(flags)

        assert flags.isDeletedAt is None
        assert flags.isUpdatedAt is None


class TestTokenModel:
    def test_create_token(self, session: Session):
        user = User(
            email="test@example.com",
            firstname="John",
            lastname="Doe",
            password="hashedpwd",
        )
        session.add(user)
        session.commit()

        token = Token(userEmail="test@example.com", tokenType="signup")
        session.add(token)
        session.commit()
        session.refresh(token)

        assert token.id is not None
        assert token.token is not None
        assert len(token.token) > 20
        assert token.isValid is True
        assert token.tokenType == "signup"

    def test_token_generates_otp(self, session: Session):
        user = User(
            email="test@example.com",
            firstname="John",
            lastname="Doe",
            password="hashedpwd",
        )
        session.add(user)
        session.commit()

        token = Token(userEmail="test@example.com")
        session.add(token)
        session.commit()
        session.refresh(token)

        assert token.otpCode is not None
        assert len(token.otpCode) == 5
        assert re.match(r"^\d{5}$", token.otpCode)

    def test_token_default_type_is_auth(self, session: Session):
        user = User(
            email="test@example.com",
            firstname="John",
            lastname="Doe",
            password="hashedpwd",
        )
        session.add(user)
        session.commit()

        token = Token(userEmail="test@example.com")
        assert token.tokenType == "auth"


class TestOnboardingModel:
    def test_create_onboarding(self, session: Session):
        row = Onboarding(
            email="new@example.com",
            firstname="New",
            lastname="User",
            password="hashedpwd",
        )
        session.add(row)
        session.commit()
        session.refresh(row)

        assert row.id is not None
        assert row.email == "new@example.com"
        assert row.isEmailVerified is False
        assert row.createdAt is not None

    def test_onboarding_optional_fields_default_none(self, session: Session):
        row = Onboarding(
            email="a@b.com",
            firstname="A",
            lastname="B",
            password="x",
        )
        session.add(row)
        session.commit()
        session.refresh(row)

        assert row.phoneNumber is None
        assert row.profileImageUrl is None

    def test_onboarding_isDeletedAt_defaults_none(self, session: Session):
        row = Onboarding(email="x@y.com", firstname="A", lastname="B", password="x")
        session.add(row)
        session.commit()
        session.refresh(row)
        assert row.isDeletedAt is None

from app.util import pwd_context


class TestPasswordHashing:
    def test_hash_returns_bcrypt_string(self):
        hashed = pwd_context.hash("mypassword")
        assert hashed.startswith("$2b$")

    def test_hash_is_not_plaintext(self):
        hashed = pwd_context.hash("mypassword")
        assert hashed != "mypassword"

    def test_verify_correct_password(self):
        hashed = pwd_context.hash("mypassword")
        assert pwd_context.verify("mypassword", hashed) is True

    def test_verify_wrong_password(self):
        hashed = pwd_context.hash("mypassword")
        assert pwd_context.verify("wrongpassword", hashed) is False

    def test_different_hashes_for_same_password(self):
        h1 = pwd_context.hash("mypassword")
        h2 = pwd_context.hash("mypassword")
        assert h1 != h2

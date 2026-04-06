# tests/unit/test_core/test_security.py
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from jose import jwt

from src.core.config import settings
from src.core.security import (
    create_access_token,
    decode_access_token,
    get_password_hash,
    get_user_by_email,
    get_user_by_id,
    verify_password,
)
from src.models.user import User


class TestPasswordHashing:
    def test_get_password_hash_returns_string(self):
        password = "my_secure_password"
        hashed = get_password_hash(password)

        assert isinstance(hashed, str)
        assert len(hashed) > 0
        assert hashed != password

    def test_get_password_hash_different_for_same_password(self):
        password = "same_password"
        hash1 = get_password_hash(password)
        hash2 = get_password_hash(password)

        assert hash1 != hash2

    def test_get_password_hash_with_empty_string(self):
        hashed = get_password_hash("")
        assert isinstance(hashed, str)
        assert len(hashed) > 0

    def test_get_password_hash_with_long_password(self):
        long_password = "a" * 100
        truncated_password = long_password[:72]
        hashed = get_password_hash(truncated_password)
        assert isinstance(hashed, str)
        assert len(hashed) > 0
        assert verify_password(truncated_password, hashed) is True

    def test_verify_password_correct(self):
        password = "correct_password"
        hashed = get_password_hash(password)

        assert verify_password(password, hashed) is True

    def test_verify_password_incorrect(self):
        password = "correct_password"
        wrong_password = "wrong_password"
        hashed = get_password_hash(password)

        assert verify_password(wrong_password, hashed) is False

    def test_verify_password_with_empty_string(self):
        hashed = get_password_hash("")
        assert verify_password("", hashed) is True
        assert verify_password("non_empty", hashed) is False

    def test_verify_password_with_special_characters(self):
        password = "P@ssw0rd!@#$%^&*()"
        hashed = get_password_hash(password)

        assert verify_password(password, hashed) is True
        assert verify_password("P@ssw0rd!@#$%^&*()_wrong", hashed) is False

    def test_verify_password_unicode(self):
        password = "пароль_с_русскими_символами"
        hashed = get_password_hash(password)

        assert verify_password(password, hashed) is True


class TestJWTToken:
    def test_create_access_token_default_expiry(self):
        data = {"sub": "user@example.com", "user_id": str(uuid4())}
        token = create_access_token(data)

        assert isinstance(token, str)
        assert len(token) > 0

        decoded = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        assert decoded["sub"] == data["sub"]
        assert decoded["user_id"] == data["user_id"]
        assert "exp" in decoded

    def test_create_access_token_with_custom_expiry(self):
        data = {"sub": "user@example.com"}
        custom_expiry = timedelta(minutes=30)
        token = create_access_token(data, expires_delta=custom_expiry)

        decoded = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )

        exp_timestamp = decoded["exp"]
        expected_exp = datetime.now(timezone.utc) + custom_expiry
        assert abs(exp_timestamp - expected_exp.timestamp()) < 10

    def test_create_access_token_with_very_short_expiry(self):
        data = {"sub": "user@example.com"}
        very_short = timedelta(seconds=1)
        token = create_access_token(data, expires_delta=very_short)

        decoded = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        exp_timestamp = decoded["exp"]
        expected_exp = datetime.now(timezone.utc) + very_short
        assert abs(exp_timestamp - expected_exp.timestamp()) < 10

    def test_create_access_token_with_very_long_expiry(self):
        data = {"sub": "user@example.com"}
        very_long = timedelta(days=365)
        token = create_access_token(data, expires_delta=very_long)

        decoded = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        exp_timestamp = decoded["exp"]
        expected_exp = datetime.now(timezone.utc) + very_long
        assert abs(exp_timestamp - expected_exp.timestamp()) < 10

    def test_create_access_token_with_additional_data(self):
        data = {
            "sub": "user@example.com",
            "user_id": str(uuid4()),
            "role": "admin",
            "permissions": ["read", "write"],
        }
        token = create_access_token(data)
        decoded = decode_access_token(token)

        assert decoded["sub"] == data["sub"]
        assert decoded["user_id"] == data["user_id"]
        assert decoded["role"] == data["role"]
        assert decoded["permissions"] == data["permissions"]

    def test_decode_access_token_valid(self):
        data = {"sub": "user@example.com", "user_id": str(uuid4())}
        token = create_access_token(data)
        decoded = decode_access_token(token)

        assert decoded is not None
        assert decoded["sub"] == data["sub"]
        assert decoded["user_id"] == data["user_id"]

    def test_decode_access_token_expired(self):
        data = {"sub": "user@example.com"}
        expired_delta = timedelta(seconds=-1)
        token = create_access_token(data, expires_delta=expired_delta)
        decoded = decode_access_token(token)

        assert decoded is None

    def test_decode_access_token_invalid_signature(self):
        data = {"sub": "user@example.com"}
        token = create_access_token(data)

        parts = token.split(".")
        corrupted_token = f"{parts[0]}.{parts[1]}.invalid_signature"

        decoded = decode_access_token(corrupted_token)
        assert decoded is None

    def test_decode_access_token_malformed(self):
        invalid_tokens = [
            "not_a_token",
            "invalid.token.format",
            "",
            "a.b.c.d",
        ]

        for token in invalid_tokens:
            decoded = decode_access_token(token)
            assert decoded is None

    def test_decode_access_token_wrong_algorithm(self):
        data = {"sub": "user@example.com"}
        wrong_secret_token = jwt.encode(
            data, "wrong_secret_key", algorithm=settings.ALGORITHM
        )

        decoded = decode_access_token(wrong_secret_token)
        assert decoded is None

        valid_token = jwt.encode(
            data, settings.SECRET_KEY, algorithm=settings.ALGORITHM
        )
        parts = valid_token.split(".")
        corrupted = f"{parts[0]}.{parts[1]}.corrupted"
        assert decode_access_token(corrupted) is None


class TestUserDatabaseQueries:
    @pytest.mark.asyncio
    async def test_get_user_by_email_found(self, db_session):
        user_id = uuid4()
        email = "test@example.com"
        user = User(
            id=user_id, email=email, hashed_password="hashed_password", role="user"
        )
        db_session.add(user)
        await db_session.commit()

        found_user = await get_user_by_email(db_session, email)

        assert found_user is not None
        assert found_user.id == user_id
        assert found_user.email == email

    @pytest.mark.asyncio
    async def test_get_user_by_email_not_found(self, db_session):
        found_user = await get_user_by_email(db_session, "nonexistent@example.com")
        assert found_user is None

    @pytest.mark.asyncio
    async def test_get_user_by_email_empty_string(self, db_session):
        found_user = await get_user_by_email(db_session, "")
        assert found_user is None

    @pytest.mark.asyncio
    async def test_get_user_by_email_case_sensitive(self, db_session):
        email = "Test@Example.com"
        user = User(
            id=uuid4(), email=email, hashed_password="hashed_password", role="user"
        )
        db_session.add(user)
        await db_session.commit()

        found_user = await get_user_by_email(db_session, "test@example.com")
        assert found_user is None

    @pytest.mark.asyncio
    async def test_get_user_by_id_found(self, db_session):
        user_id = uuid4()
        user = User(
            id=user_id,
            email="test@example.com",
            hashed_password="hashed_password",
            role="user",
        )
        db_session.add(user)
        await db_session.commit()

        found_user = await get_user_by_id(db_session, str(user_id))

        assert found_user is not None
        assert found_user.id == user_id

    @pytest.mark.asyncio
    async def test_get_user_by_id_not_found(self, db_session):
        non_existent_id = str(uuid4())
        found_user = await get_user_by_id(db_session, non_existent_id)
        assert found_user is None

    @pytest.mark.asyncio
    async def test_get_user_by_id_invalid_uuid(self, db_session):
        try:
            found_user = await get_user_by_id(db_session, "not-a-uuid")
            assert found_user is None
        except Exception as e:
            pytest.fail(
                f"get_user_by_id raised {type(e).__name__} instead of returning None"
            )

    @pytest.mark.asyncio
    async def test_get_user_by_id_empty_string(self, db_session):
        try:
            found_user = await get_user_by_id(db_session, "")
            assert found_user is None
        except Exception as e:
            pytest.fail(
                f"get_user_by_id raised {type(e).__name__} instead of returning None"
            )

    @pytest.mark.asyncio
    async def test_get_user_by_id_with_uuid_object(self, db_session):
        user_id = uuid4()
        user = User(
            id=user_id,
            email="test@example.com",
            hashed_password="hashed_password",
            role="user",
        )
        db_session.add(user)
        await db_session.commit()

        found_user = await get_user_by_id(db_session, user_id)

        assert found_user is not None
        assert found_user.id == user_id


class TestSecurityIntegration:
    def test_password_hash_verify_cycle(self):
        passwords = [
            "simple",
            "Complex_P@ssw0rd!",
            "123456",
            "a" * 70,
            "пароль_русский",
            "😀😃😄😁",
        ]

        for password in passwords:
            hashed = get_password_hash(password)
            assert verify_password(password, hashed) is True

            wrong_password = password + "_wrong"
            if len(wrong_password.encode("utf-8")) > 72:
                wrong_password = wrong_password[:72]

            assert verify_password(wrong_password, hashed) is False

    def test_jwt_create_decode_cycle(self):
        test_data = [
            {"sub": "user1@example.com"},
            {"sub": "user2@example.com", "role": "admin"},
            {
                "user_id": str(uuid4()),
                "email": "test@example.com",
                "permissions": ["read", "write"],
            },
        ]

        for data in test_data:
            token = create_access_token(data)
            decoded = decode_access_token(token)
            assert decoded is not None
            for key, value in data.items():
                assert decoded[key] == value

    @pytest.mark.asyncio
    async def test_user_retrieval_with_real_db(self, db_session):
        users = [
            User(
                id=uuid4(),
                email=f"user{i}@example.com",
                hashed_password="hash",
                role="user",
            )
            for i in range(5)
        ]

        for user in users:
            db_session.add(user)
        await db_session.commit()

        for user in users:
            found_by_email = await get_user_by_email(db_session, user.email)
            assert found_by_email is not None
            assert found_by_email.id == user.id

            found_by_id = await get_user_by_id(db_session, str(user.id))
            assert found_by_id is not None
            assert found_by_id.email == user.email

    def test_jwt_token_without_expiry(self):
        data = {"sub": "test@example.com"}
        token = create_access_token(data, expires_delta=None)
        decoded = decode_access_token(token)

        assert decoded is not None
        assert "exp" in decoded

        expected_exp = datetime.now(timezone.utc) + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
        exp_timestamp = decoded["exp"]
        assert abs(exp_timestamp - expected_exp.timestamp()) < 10

import pytest


class TestAuthEndpoints:
    @pytest.mark.asyncio
    async def test_dummy_login_admin(self, db_session, async_client):
        """Тест получения токена для admin через dummyLogin"""
        response = await async_client.post("/dummyLogin", json={"role": "admin"})

        assert response.status_code == 200
        data = response.json()
        assert "token" in data
        assert data["token"] is not None
        assert len(data["token"]) > 0

    @pytest.mark.asyncio
    async def test_dummy_login_user(self, db_session, async_client):
        """Тест получения токена для user через dummyLogin"""
        response = await async_client.post("/dummyLogin", json={"role": "user"})

        assert response.status_code == 200
        data = response.json()
        assert "token" in data
        assert data["token"] is not None

    @pytest.mark.asyncio
    async def test_dummy_login_invalid_role(self, db_session, async_client):
        """Тест с невалидной ролью"""
        response = await async_client.post("/dummyLogin", json={"role": "invalid_role"})

        assert response.status_code == 400
        data = response.json()
        # Проверяем разные возможные форматы ошибок
        if "error" in data:
            assert data["error"]["code"] == "INVALID_REQUEST"
        elif "detail" in data:
            # Если используется стандартный FastAPI формат
            assert "invalid" in str(data["detail"]).lower()
        else:
            # Если формат другой, просто проверяем что есть сообщение об ошибке
            assert "error" in data or "detail" in data

    @pytest.mark.asyncio
    async def test_register_success(self, db_session, async_client):
        """Тест успешной регистрации"""
        response = await async_client.post(
            "/register",
            json={
                "email": "newuser@example.com",
                "password": "password123",
                "role": "user",
            },
        )

        assert response.status_code == 201
        data = response.json()
        assert "user" in data
        assert data["user"]["email"] == "newuser@example.com"
        assert data["user"]["role"] == "user"
        assert "id" in data["user"]

    @pytest.mark.asyncio
    async def test_register_duplicate_email(self, db_session, test_user, async_client):
        """Тест регистрации с уже существующим email"""
        response = await async_client.post(
            "/register",
            json={"email": test_user.email, "password": "password123", "role": "user"},
        )

        assert response.status_code == 400
        data = response.json()

        # Проверяем разные возможные форматы ошибок
        if "error" in data:
            assert data["error"]["code"] == "INVALID_REQUEST"
            assert "already registered" in data["error"]["message"].lower()
        elif "detail" in data:
            # Если используется стандартный FastAPI формат
            assert "already registered" in str(data["detail"]).lower()
        else:
            # Если формат другой, просто проверяем статус код
            assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_register_admin_role(self, db_session, async_client):
        """Тест регистрации с ролью admin"""
        response = await async_client.post(
            "/register",
            json={
                "email": "newadmin@example.com",
                "password": "admin123",
                "role": "admin",
            },
        )

        assert response.status_code == 201
        data = response.json()
        assert data["user"]["role"] == "admin"

    @pytest.mark.asyncio
    async def test_login_success(self, db_session, async_client):
        """Тест успешного логина"""
        # Сначала регистрируем пользователя
        register_response = await async_client.post(
            "/register",
            json={
                "email": "logintest@example.com",
                "password": "testpass123",
                "role": "user",
            },
        )
        assert register_response.status_code == 201

        # Пробуем залогиниться
        response = await async_client.post(
            "/login", json={"email": "logintest@example.com", "password": "testpass123"}
        )

        assert response.status_code == 200
        data = response.json()
        assert "token" in data
        assert data["token"] is not None

    @pytest.mark.asyncio
    async def test_login_wrong_password(self, db_session, async_client):
        """Тест логина с неправильным паролем"""
        # Сначала регистрируем пользователя
        register_response = await async_client.post(
            "/register",
            json={
                "email": "wrongpass@example.com",
                "password": "correctpass",
                "role": "user",
            },
        )
        assert register_response.status_code == 201

        # Пробуем залогиниться с неправильным паролем
        response = await async_client.post(
            "/login", json={"email": "wrongpass@example.com", "password": "wrongpass"}
        )

        assert response.status_code == 401
        data = response.json()

        # Проверяем разные возможные форматы ошибок
        if "error" in data:
            assert data["error"]["code"] == "UNAUTHORIZED"
        elif "detail" in data:
            # Если используется стандартный FastAPI формат
            assert (
                "incorrect" in str(data["detail"]).lower()
                or "invalid" in str(data["detail"]).lower()
            )
        else:
            # Если формат другой, просто проверяем статус код
            assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_login_nonexistent_user(self, db_session, async_client):
        """Тест логина несуществующего пользователя"""
        response = await async_client.post(
            "/login", json={"email": "nonexistent@example.com", "password": "password"}
        )

        assert response.status_code == 401
        data = response.json()

        # Проверяем разные возможные форматы ошибок
        if "error" in data:
            assert data["error"]["code"] == "UNAUTHORIZED"
        elif "detail" in data:
            # Если используется стандартный FastAPI формат
            assert (
                "incorrect" in str(data["detail"]).lower()
                or "invalid" in str(data["detail"]).lower()
                or "not found" in str(data["detail"]).lower()
            )
        else:
            # Если формат другой, просто проверяем статус код
            assert response.status_code == 401

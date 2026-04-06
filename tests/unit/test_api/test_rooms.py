import pytest


class TestRoomsEndpoints:
    @pytest.mark.asyncio
    async def test_list_rooms_empty(self, db_session, admin_token, async_client):
        """Получение списка комнат когда их нет"""
        response = await async_client.get(
            "/rooms/list", headers={"Authorization": f"Bearer {admin_token}"}
        )

        assert response.status_code == 200
        data = response.json()
        assert "rooms" in data
        assert data["rooms"] == []

    @pytest.mark.asyncio
    async def test_list_rooms_with_data(
        self, db_session, admin_token, test_room, async_client
    ):
        """Получение списка комнат с данными"""
        response = await async_client.get(
            "/rooms/list", headers={"Authorization": f"Bearer {admin_token}"}
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["rooms"]) >= 1
        # Находим нашу тестовую комнату
        room_names = [room["name"] for room in data["rooms"]]
        assert test_room.name in room_names

    @pytest.mark.asyncio
    async def test_list_rooms_unauthorized(self, db_session, async_client):
        """Получение списка комнат без авторизации"""
        response = await async_client.get("/rooms/list")

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_create_room_success(self, db_session, admin_token, async_client):
        """Успешное создание комнаты админом"""
        response = await async_client.post(
            "/rooms/create",
            json={"name": "New Conference Room"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 201
        data = response.json()
        assert "room" in data
        assert data["room"]["name"] == "New Conference Room"
        assert "id" in data["room"]

    @pytest.mark.asyncio
    async def test_create_room_duplicate_name(
        self, db_session, admin_token, test_room, async_client
    ):
        """Создание комнаты с дублирующимся именем"""
        response = await async_client.post(
            "/rooms/create",
            json={"name": test_room.name},
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 400
        data = response.json()
        # Проверяем разные возможные форматы ошибок
        if "error" in data:
            assert data["error"]["code"] == "INVALID_REQUEST"
            assert "already exists" in data["error"]["message"].lower()
        else:
            assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_create_room_forbidden_for_user(
        self, db_session, user_token, async_client
    ):
        """Создание комнаты обычным пользователем (должно быть запрещено)"""
        response = await async_client.post(
            "/rooms/create",
            json={"name": "User Room"},
            headers={"Authorization": f"Bearer {user_token}"},
        )

        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_create_room_unauthorized(self, db_session, async_client):
        """Создание комнаты без авторизации"""
        response = await async_client.post(
            "/rooms/create", json={"name": "No Auth Room"}
        )

        assert response.status_code == 401

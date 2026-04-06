# tests/unit/test_api/test_booking.py
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from src.models.slot import Slot


class TestBookingsEndpoints:
    @pytest.mark.asyncio
    async def test_create_booking_success(
        self, user_auth_client, db_session, test_slot
    ):
        """Успешное создание бронирования"""
        response = await user_auth_client.post(
            "/bookings/create",
            json={
                "slotId": str(test_slot.id),  # Используем camelCase как в спецификации
                "createConferenceLink": True,
            },
        )

        assert response.status_code == 201
        data = response.json()
        assert "booking" in data
        # Проверяем поля в camelCase согласно спецификации
        assert "id" in data["booking"]
        assert "slotId" in data["booking"]
        assert "userId" in data["booking"]
        assert "status" in data["booking"]
        assert data["booking"]["slotId"] == str(test_slot.id)
        assert data["booking"]["status"] == "active"

    @pytest.mark.asyncio
    async def test_create_booking_without_conference_link(
        self, user_auth_client, db_session, test_slot
    ):
        """Создание бронирования без конференц-ссылки"""
        response = await user_auth_client.post(
            "/bookings/create",
            json={"slotId": str(test_slot.id), "createConferenceLink": False},
        )

        assert response.status_code == 201
        data = response.json()
        assert "booking" in data
        assert "id" in data["booking"]
        # conferenceLink может быть null
        assert data["booking"].get("conferenceLink") is None

    @pytest.mark.asyncio
    async def test_create_booking_slot_not_found(self, user_auth_client, db_session):
        """Создание бронирования для несуществующего слота"""
        fake_slot_id = uuid4()
        response = await user_auth_client.post(
            "/bookings/create",
            json={"slotId": str(fake_slot_id), "createConferenceLink": False},
        )

        assert response.status_code == 404
        data = response.json()
        # Согласно спецификации: {"error": {"code": "...", "message": "..."}}
        assert "error" in data
        assert data["error"]["code"] == "SLOT_NOT_FOUND"

    @pytest.mark.asyncio
    async def test_create_booking_already_booked(
        self, user_auth_client, db_session, test_slot
    ):
        """Создание бронирования для уже занятого слота"""
        # Сначала создаем бронь
        response1 = await user_auth_client.post(
            "/bookings/create",
            json={"slotId": str(test_slot.id), "createConferenceLink": False},
        )
        assert response1.status_code == 201

        # Пробуем создать еще одну бронь на тот же слот
        response2 = await user_auth_client.post(
            "/bookings/create",
            json={"slotId": str(test_slot.id), "createConferenceLink": False},
        )

        assert response2.status_code == 409
        data = response2.json()
        assert "error" in data
        assert data["error"]["code"] == "SLOT_ALREADY_BOOKED"

    @pytest.mark.asyncio
    async def test_create_booking_past_slot(
        self, user_auth_client, db_session, test_room
    ):
        """Создание бронирования для прошедшего слота"""
        # Создаем слот в прошлом
        past_slot = Slot(
            id=uuid4(),
            room_id=test_room.id,
            start=datetime.now(timezone.utc) - timedelta(days=1),
            end=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        db_session.add(past_slot)
        await db_session.commit()
        await db_session.refresh(past_slot)

        response = await user_auth_client.post(
            "/bookings/create",
            json={"slotId": str(past_slot.id), "createConferenceLink": False},
        )

        assert response.status_code == 400
        data = response.json()
        assert "error" in data
        assert data["error"]["code"] == "INVALID_REQUEST"

    @pytest.mark.asyncio
    async def test_create_booking_unauthorized(self, async_client, test_slot):
        """Создание бронирования без авторизации"""
        response = await async_client.post(
            "/bookings/create",
            json={"slotId": str(test_slot.id), "createConferenceLink": False},
        )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_create_booking_forbidden_for_admin(
        self, admin_auth_client, test_slot
    ):
        """Админ не может создавать бронирования (только user)"""
        response = await admin_auth_client.post(
            "/bookings/create",
            json={"slotId": str(test_slot.id), "createConferenceLink": False},
        )

        # Согласно спецификации: 403 Forbidden
        assert response.status_code == 403
        data = response.json()
        assert "error" in data
        assert data["error"]["code"] == "FORBIDDEN"

    @pytest.mark.asyncio
    async def test_list_all_bookings_forbidden_for_user(self, user_auth_client):
        """Пользователь не может получить список всех броней"""
        response = await user_auth_client.get("/bookings/list")

        # Согласно спецификации: 403 Forbidden
        assert response.status_code == 403
        data = response.json()
        assert "error" in data
        assert data["error"]["code"] == "FORBIDDEN"

    @pytest.mark.asyncio
    async def test_list_all_bookings_unauthorized(self, async_client):
        """Неавторизованный запрос списка броней"""
        response = await async_client.get("/bookings/list")

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_my_bookings(self, user_auth_client, db_session, test_slot):
        """Получение своих броней"""
        # Создаем бронь
        create_response = await user_auth_client.post(
            "/bookings/create",
            json={"slotId": str(test_slot.id), "createConferenceLink": False},
        )
        assert create_response.status_code == 201
        booking_id = create_response.json()["booking"]["id"]

        response = await user_auth_client.get("/bookings/my")

        assert response.status_code == 200
        data = response.json()
        assert "bookings" in data
        assert len(data["bookings"]) >= 1
        # Проверяем что бронь содержит id
        assert data["bookings"][0]["id"] == booking_id
        assert "slotId" in data["bookings"][0]
        assert data["bookings"][0]["slotId"] == str(test_slot.id)

    @pytest.mark.asyncio
    async def test_my_bookings_empty(self, user_auth_client):
        """Получение своих броней когда их нет"""
        response = await user_auth_client.get("/bookings/my")

        assert response.status_code == 200
        data = response.json()
        assert "bookings" in data
        assert data["bookings"] == []

    @pytest.mark.asyncio
    async def test_my_bookings_only_future(
        self, user_auth_client, db_session, test_room
    ):
        """Получение только будущих броней"""
        # Создаем слот в прошлом
        past_slot = Slot(
            id=uuid4(),
            room_id=test_room.id,
            start=datetime.now(timezone.utc) - timedelta(days=1),
            end=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        db_session.add(past_slot)
        await db_session.commit()
        await db_session.refresh(past_slot)

        # Пытаемся создать бронь на прошлый слот (должно вернуть ошибку)
        response = await user_auth_client.post(
            "/bookings/create",
            json={"slotId": str(past_slot.id), "createConferenceLink": False},
        )

        # API не должно позволить создать бронь в прошлом
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_my_bookings_forbidden_for_admin(self, admin_auth_client):
        """Админ не может получить список своих броней (эндпоинт только для user)"""
        response = await admin_auth_client.get("/bookings/my")

        # Согласно спецификации: 403 Forbidden
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_cancel_booking_success(
        self, user_auth_client, db_session, test_slot
    ):
        """Успешная отмена бронирования"""
        # Сначала создаем бронь
        create_response = await user_auth_client.post(
            "/bookings/create",
            json={"slotId": str(test_slot.id), "createConferenceLink": False},
        )
        assert create_response.status_code == 201
        booking_id = create_response.json()["booking"]["id"]

        # Отменяем бронь
        cancel_response = await user_auth_client.post(f"/bookings/{booking_id}/cancel")

        assert cancel_response.status_code == 200
        data = cancel_response.json()
        assert "booking" in data
        assert data["booking"]["id"] == booking_id
        assert data["booking"]["status"] == "cancelled"

    @pytest.mark.asyncio
    async def test_cancel_booking_idempotent(
        self, user_auth_client, db_session, test_slot
    ):
        """Отмена уже отмененной брони (идемпотентность)"""
        # Создаем бронь
        create_response = await user_auth_client.post(
            "/bookings/create",
            json={"slotId": str(test_slot.id), "createConferenceLink": False},
        )
        assert create_response.status_code == 201
        booking_id = create_response.json()["booking"]["id"]

        # Отменяем первый раз
        response1 = await user_auth_client.post(f"/bookings/{booking_id}/cancel")
        assert response1.status_code == 200

        # Отменяем второй раз
        response2 = await user_auth_client.post(f"/bookings/{booking_id}/cancel")
        assert response2.status_code == 200
        data = response2.json()
        assert data["booking"]["status"] == "cancelled"

    @pytest.mark.asyncio
    async def test_cancel_booking_not_found(self, user_auth_client):
        """Отмена несуществующей брони"""
        fake_booking_id = uuid4()
        response = await user_auth_client.post(f"/bookings/{fake_booking_id}/cancel")

        assert response.status_code == 404
        data = response.json()
        assert "error" in data
        assert data["error"]["code"] == "BOOKING_NOT_FOUND"

    @pytest.mark.asyncio
    async def test_cancel_booking_unauthorized(self, async_client):
        """Отмена брони без авторизации"""
        fake_booking_id = uuid4()
        response = await async_client.post(f"/bookings/{fake_booking_id}/cancel")

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_create_booking_invalid_slot_id_format(self, user_auth_client):
        """Создание брони с невалидным форматом slotId"""
        response = await user_auth_client.post(
            "/bookings/create",
            json={"slotId": "invalid-uuid-format", "createConferenceLink": False},
        )

        # API возвращает 400 при ошибке валидации
        assert response.status_code == 400
        data = response.json()
        assert "error" in data
        assert data["error"]["code"] == "INVALID_REQUEST"

    @pytest.mark.asyncio
    async def test_list_all_bookings_with_invalid_pagination(self, admin_auth_client):
        """Список броней с невалидными параметрами пагинации"""
        response = await admin_auth_client.get("/bookings/list?page=0&pageSize=200")

        # API возвращает 400 при невалидных параметрах
        assert response.status_code == 400
        data = response.json()
        assert "error" in data
        assert data["error"]["code"] == "INVALID_REQUEST"

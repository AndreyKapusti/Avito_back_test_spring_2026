from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest

from src.core.config import settings
from src.models.booking import Booking
from src.models.room import Room
from src.models.slot import Slot
from src.models.user import User
from src.services.booking_service import BookingService


class TestBookingService:
    @pytest.mark.asyncio
    async def test_create_booking_success(self, db_session):
        """Успешное создание брони"""
        # Создаем пользователя с фиксированным UUID из настроек
        user = User(
            id=UUID(settings.USER_USER_ID), email="user@example.com", role="user"
        )
        db_session.add(user)
        await db_session.flush()

        # Создаем комнату
        room = Room(id=uuid4(), name="Test Room")
        db_session.add(room)
        await db_session.flush()

        # Создаем слот
        slot = Slot(
            id=uuid4(),
            room_id=room.id,
            start=datetime.now(timezone.utc) + timedelta(days=1),
            end=datetime.now(timezone.utc) + timedelta(days=1, minutes=30),
        )
        db_session.add(slot)
        await db_session.commit()

        service = BookingService(db_session)
        booking = await service.create_booking(slot.id, user.id)

        assert booking.id is not None
        assert booking.status == "active"

    @pytest.mark.asyncio
    async def test_create_booking_slot_not_found(self, db_session):
        """Бронь несуществующего слота"""
        # Создаем пользователя
        user = User(
            id=UUID(settings.USER_USER_ID), email="user@example.com", role="user"
        )
        db_session.add(user)
        await db_session.commit()

        service = BookingService(db_session)

        with pytest.raises(ValueError, match="Slot not found"):
            await service.create_booking(uuid4(), user.id)

    @pytest.mark.asyncio
    async def test_create_booking_past_slot(self, db_session):
        """Бронь слота в прошлом"""
        # Создаем пользователя
        user = User(
            id=UUID(settings.USER_USER_ID), email="user@example.com", role="user"
        )
        db_session.add(user)
        await db_session.flush()

        # Создаем комнату
        room = Room(id=uuid4(), name="Test Room")
        db_session.add(room)
        await db_session.flush()

        # Создаем слот в прошлом
        slot = Slot(
            id=uuid4(),
            room_id=room.id,
            start=datetime.now(timezone.utc) - timedelta(days=1),
            end=datetime.now(timezone.utc) - timedelta(days=1, minutes=30),
        )
        db_session.add(slot)
        await db_session.commit()

        service = BookingService(db_session)

        with pytest.raises(ValueError, match="Cannot book a slot in the past"):
            await service.create_booking(slot.id, user.id)

    @pytest.mark.asyncio
    async def test_get_user_bookings_future_only(self, db_session):
        """Получение только будущих броней пользователя"""
        user = User(id=UUID(settings.USER_USER_ID), email="user@test.com", role="user")
        db_session.add(user)

        room = Room(id=uuid4(), name="Test Room")
        db_session.add(room)
        await db_session.flush()

        # Слот в будущем
        future_slot = Slot(
            id=uuid4(),
            room_id=room.id,
            start=datetime.now(timezone.utc) + timedelta(days=1),
            end=datetime.now(timezone.utc) + timedelta(days=1, minutes=30),
        )
        db_session.add(future_slot)

        # Слот в прошлом
        past_slot = Slot(
            id=uuid4(),
            room_id=room.id,
            start=datetime.now(timezone.utc) - timedelta(days=2),
            end=datetime.now(timezone.utc) - timedelta(days=2, minutes=30),
        )
        db_session.add(past_slot)
        await db_session.flush()

        # Будущая бронь
        future_booking = Booking(
            id=uuid4(), slot_id=future_slot.id, user_id=user.id, status="active"
        )
        db_session.add(future_booking)

        # Прошлая бронь
        past_booking = Booking(
            id=uuid4(), slot_id=past_slot.id, user_id=user.id, status="active"
        )
        db_session.add(past_booking)
        await db_session.commit()

        service = BookingService(db_session)
        bookings = await service.get_user_bookings(user.id, future_only=True)

        assert len(bookings) == 1
        assert bookings[0].slot_id == future_slot.id

    @pytest.mark.asyncio
    async def test_get_all_bookings_paginated(self, db_session):
        """Пагинация списка всех броней"""
        user = User(id=UUID(settings.USER_USER_ID), email="user@test.com", role="user")
        db_session.add(user)

        room = Room(id=uuid4(), name="Test Room")
        db_session.add(room)
        await db_session.flush()

        # Создаем 25 броней
        for i in range(25):
            slot = Slot(
                id=uuid4(),
                room_id=room.id,
                start=datetime.now(timezone.utc) + timedelta(days=i + 1),
                end=datetime.now(timezone.utc) + timedelta(days=i + 1, minutes=30),
            )
            db_session.add(slot)
            await db_session.flush()

            booking = Booking(
                id=uuid4(), slot_id=slot.id, user_id=user.id, status="active"
            )
            db_session.add(booking)

        await db_session.commit()

        service = BookingService(db_session)

        # Первая страница (20 записей)
        bookings_page1, total1 = await service.get_all_bookings(page=1, page_size=20)
        assert len(bookings_page1) == 20
        assert total1 == 25

        # Вторая страница (5 записей)
        bookings_page2, total2 = await service.get_all_bookings(page=2, page_size=20)
        assert len(bookings_page2) == 5
        assert total2 == 25

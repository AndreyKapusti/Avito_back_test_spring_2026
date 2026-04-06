from datetime import date, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest

from src.core.config import settings
from src.models.booking import Booking
from src.models.room import Room
from src.models.slot import Slot
from src.models.user import User
from src.services.slot_service import SlotService


class TestSlotService:
    @pytest.mark.asyncio
    async def test_get_available_slots_empty(self, db_session):
        """Нет слотов — пустой список"""
        room_id = uuid4()
        service = SlotService(db_session)

        slots = await service.get_available_slots_optimized(room_id, date.today())

        assert slots == []

    @pytest.mark.asyncio
    async def test_get_available_slots_with_free_slots(self, db_session):
        """Есть свободные слоты"""
        user = User(id=UUID(settings.USER_USER_ID), email="user@test.com", role="user")
        db_session.add(user)

        room = Room(id=uuid4(), name="Test Room")
        db_session.add(room)
        await db_session.flush()

        slot = Slot(
            id=uuid4(),
            room_id=room.id,
            start=datetime.now(timezone.utc) + timedelta(days=1),
            end=datetime.now(timezone.utc) + timedelta(days=1, minutes=30),
        )
        db_session.add(slot)
        await db_session.commit()

        service = SlotService(db_session)
        target_date = (datetime.now(timezone.utc) + timedelta(days=1)).date()
        slots = await service.get_available_slots_optimized(room.id, target_date)

        assert len(slots) == 1
        assert slots[0].id == slot.id

    @pytest.mark.asyncio
    async def test_get_available_slots_with_booked_slot(self, db_session):
        """Слот занят броней — не показывается"""
        user = User(id=UUID(settings.USER_USER_ID), email="user@test.com", role="user")
        db_session.add(user)

        room = Room(id=uuid4(), name="Test Room")
        db_session.add(room)
        await db_session.flush()

        slot = Slot(
            id=uuid4(),
            room_id=room.id,
            start=datetime.now(timezone.utc) + timedelta(days=1),
            end=datetime.now(timezone.utc) + timedelta(days=1, minutes=30),
        )
        db_session.add(slot)
        await db_session.flush()

        booking = Booking(id=uuid4(), slot_id=slot.id, user_id=user.id, status="active")
        db_session.add(booking)
        await db_session.commit()

        service = SlotService(db_session)
        target_date = (datetime.now(timezone.utc) + timedelta(days=1)).date()
        slots = await service.get_available_slots_optimized(room.id, target_date)

        assert len(slots) == 0

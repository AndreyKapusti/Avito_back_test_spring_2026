from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import pytest

from src.models.room import Room
from src.models.schedule import Schedule
from src.models.slot import Slot
from src.schemas.schedule import ScheduleCreate
from src.services.schedule_service import ScheduleService


class TestScheduleService:
    @pytest.mark.asyncio
    async def test_create_schedule_success(self, db_session):
        """Успешное создание расписания"""
        room = Room(id=uuid4(), name="Test Room")
        db_session.add(room)
        await db_session.commit()

        schedule_data = ScheduleCreate(
            room_id=str(room.id),
            days_of_week=[1, 2, 3, 4, 5],
            start_time="09:00",
            end_time="18:00",
        )

        service = ScheduleService(db_session)
        schedule = await service.create_schedule(schedule_data)

        assert schedule.id is not None
        assert schedule.room_id == room.id
        assert schedule.days_of_week == [1, 2, 3, 4, 5]
        assert schedule.start_time == "09:00"
        assert schedule.end_time == "18:00"

    @pytest.mark.asyncio
    async def test_create_schedule_room_not_found(self, db_session):
        """Создание расписания для несуществующей комнаты"""
        schedule_data = ScheduleCreate(
            room_id=str(uuid4()), days_of_week=[1], start_time="09:00", end_time="10:00"
        )

        service = ScheduleService(db_session)

        with pytest.raises(ValueError, match="Room not found"):
            await service.create_schedule(schedule_data)

    @pytest.mark.asyncio
    async def test_create_schedule_duplicate(self, db_session):
        """Повторное создание расписания для одной комнаты"""
        room = Room(id=uuid4(), name="Test Room")
        db_session.add(room)
        await db_session.commit()

        schedule_data = ScheduleCreate(
            room_id=str(room.id), days_of_week=[1], start_time="09:00", end_time="10:00"
        )

        service = ScheduleService(db_session)
        await service.create_schedule(schedule_data)

        with pytest.raises(ValueError, match="already exists"):
            await service.create_schedule(schedule_data)

    @pytest.mark.asyncio
    async def test_get_schedule_by_room_found(self, db_session):
        """Получение расписания по комнате — найдено"""
        room = Room(id=uuid4(), name="Test Room")
        db_session.add(room)
        await db_session.commit()

        schedule = Schedule(
            id=uuid4(),
            room_id=room.id,
            days_of_week=[1, 2, 3],
            start_time="10:00",
            end_time="20:00",
        )
        db_session.add(schedule)
        await db_session.commit()

        service = ScheduleService(db_session)
        found = await service.get_schedule_by_room(room.id)

        assert found is not None
        assert found.id == schedule.id

    @pytest.mark.asyncio
    async def test_get_schedule_by_room_not_found(self, db_session):
        """Получение расписания по комнате — не найдено"""
        service = ScheduleService(db_session)
        found = await service.get_schedule_by_room(uuid4())

        assert found is None

    @pytest.mark.asyncio
    async def test_get_last_slot_for_room_empty(self, db_session):
        """Нет слотов — возвращает None"""
        service = ScheduleService(db_session)
        last_slot = await service.get_last_slot_for_room(uuid4())

        assert last_slot is None

    @pytest.mark.asyncio
    async def test_get_last_slot_for_room_with_slots(self, db_session):
        """Есть слоты — возвращает последний"""
        room = Room(id=uuid4(), name="Test Room")
        db_session.add(room)
        await db_session.flush()

        slot1 = Slot(
            id=uuid4(),
            room_id=room.id,
            start=datetime.now(timezone.utc) + timedelta(days=1),
            end=datetime.now(timezone.utc) + timedelta(days=1, minutes=30),
        )
        slot2 = Slot(
            id=uuid4(),
            room_id=room.id,
            start=datetime.now(timezone.utc) + timedelta(days=2),
            end=datetime.now(timezone.utc) + timedelta(days=2, minutes=30),
        )
        db_session.add(slot1)
        db_session.add(slot2)
        await db_session.commit()

        service = ScheduleService(db_session)
        last_slot = await service.get_last_slot_for_room(room.id)

        assert last_slot is not None
        assert last_slot.id == slot2.id

    @pytest.mark.asyncio
    async def test_generate_slots_for_room_no_schedule(self, db_session):
        """Нет расписания — генерирует 0 слотов"""
        service = ScheduleService(db_session)
        count = await service.generate_slots_for_room(uuid4())

        assert count == 0

    @pytest.mark.asyncio
    async def test_generate_slots_for_room_with_schedule(self, db_session):
        """Есть расписание — генерирует слоты"""
        room = Room(id=uuid4(), name="Test Room")
        db_session.add(room)
        await db_session.commit()

        schedule = Schedule(
            id=uuid4(),
            room_id=room.id,
            days_of_week=[1, 2, 3, 4, 5, 6, 7],
            start_time="09:00",
            end_time="10:00",
        )
        db_session.add(schedule)
        await db_session.commit()

        service = ScheduleService(db_session)
        count = await service.generate_slots_for_room(room.id, days_ahead=1)

        assert count == 4

    @pytest.mark.asyncio
    async def test_generate_slots_for_all_rooms(self, db_session):
        """Генерация слотов для всех комнат"""
        room1 = Room(id=uuid4(), name="Room 1")
        db_session.add(room1)

        schedule1 = Schedule(
            id=uuid4(),
            room_id=room1.id,
            days_of_week=[1],
            start_time="09:00",
            end_time="10:00",
        )
        db_session.add(schedule1)

        room2 = Room(id=uuid4(), name="Room 2")
        db_session.add(room2)

        schedule2 = Schedule(
            id=uuid4(),
            room_id=room2.id,
            days_of_week=[2],
            start_time="09:00",
            end_time="10:00",
        )
        db_session.add(schedule2)
        await db_session.commit()

        service = ScheduleService(db_session)
        stats = await service.generate_slots_for_all_rooms(days_ahead=1)

        assert len(stats) == 2
        assert str(room1.id) in stats
        assert str(room2.id) in stats

    @pytest.mark.asyncio
    async def test_generate_slots_for_day(self, db_session):
        """Тест генерации слотов для одного дня"""
        room_id = uuid4()
        target_date = date(2026, 4, 10)
        start_time = "09:00"
        end_time = "10:00"

        service = ScheduleService(db_session)
        slots = service._generate_slots_for_day(
            room_id, target_date, start_time, end_time
        )

        assert len(slots) == 2
        assert slots[0].room_id == room_id
        assert slots[0].start.hour == 9
        assert slots[0].start.minute == 0
        assert slots[0].end.hour == 9
        assert slots[0].end.minute == 30
        assert slots[1].start.hour == 9
        assert slots[1].start.minute == 30
        assert slots[1].end.hour == 10
        assert slots[1].end.minute == 0

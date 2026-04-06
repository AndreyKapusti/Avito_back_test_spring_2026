from datetime import date
from typing import List
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.models.room import Room
from src.models.schedule import Schedule
from src.models.slot import Slot
from src.schemas.schedule import ScheduleCreate, ScheduleResponse


class ScheduleService:
    """Сервис для работы с расписаниями и генерации слотов"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_schedule(self, schedule_data: ScheduleCreate) -> ScheduleResponse:
        """Создание расписания для переговорки (только один раз)"""
        # Проверяем, существует ли переговорка
        room_result = await self.db.execute(
            select(Room).where(Room.id == schedule_data.room_id)
        )
        room = room_result.scalar_one_or_none()
        if not room:
            raise ValueError("Room not found")

        # Проверяем, нет ли уже расписания для этой переговорки
        existing = await self.db.execute(
            select(Schedule).where(Schedule.room_id == schedule_data.room_id)
        )
        if existing.scalar_one_or_none():
            raise ValueError("Schedule for this room already exists")

        # Создаем расписание
        schedule = Schedule(
            room_id=schedule_data.room_id,
            days_of_week=schedule_data.days_of_week,
            start_time=schedule_data.start_time,
            end_time=schedule_data.end_time,
        )

        self.db.add(schedule)
        await self.db.commit()
        await self.db.refresh(schedule)

        # Генерируем слоты на ближайшие 7 дней (используем новый метод)
        await self.generate_slots_for_room(schedule.room_id, days_ahead=7)

        return ScheduleResponse.model_validate(schedule)

    def _generate_slots_for_day(
        self, room_id: UUID, day: date, start_time: str, end_time: str
    ) -> List[Slot]:
        """Генерация слотов для конкретного дня"""
        from datetime import datetime, timedelta, timezone

        slots = []

        # Парсим время
        start_hour, start_minute = map(int, start_time.split(":"))
        end_hour, end_minute = map(int, end_time.split(":"))

        # Создаем datetime объекты с timezone
        start_datetime = datetime(
            day.year, day.month, day.day, start_hour, start_minute, tzinfo=timezone.utc
        )
        end_datetime = datetime(
            day.year, day.month, day.day, end_hour, end_minute, tzinfo=timezone.utc
        )

        # Генерируем 30-минутные слоты
        current = start_datetime
        while (
            current + timedelta(minutes=settings.SLOT_DURATION_MINUTES) <= end_datetime
        ):
            slot_end = current + timedelta(minutes=settings.SLOT_DURATION_MINUTES)

            slot = Slot(room_id=room_id, start=current, end=slot_end)
            slots.append(slot)

            current = slot_end

        return slots

    async def get_schedule_by_room(self, room_id: UUID) -> Schedule | None:
        """Получение расписания по ID переговорки"""
        result = await self.db.execute(
            select(Schedule).where(Schedule.room_id == room_id)
        )
        return result.scalar_one_or_none()

    async def get_last_slot_for_room(self, room_id: UUID) -> Slot | None:
        """Получает последний слот для комнаты"""
        result = await self.db.execute(
            select(Slot)
            .where(Slot.room_id == room_id)
            .order_by(Slot.start.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def generate_slots_for_room(self, room_id: UUID, days_ahead: int = 7) -> int:
        """
        Генерирует слоты для конкретной комнаты на N дней вперед.
        Возвращает количество созданных слотов.
        """
        from datetime import datetime, timedelta, timezone

        # Получаем расписание для комнаты
        schedule = await self.get_schedule_by_room(room_id)
        if not schedule:
            return 0

        # Получаем последний существующий слот
        last_slot = await self.get_last_slot_for_room(room_id)

        # Определяем дату начала генерации
        now_utc = datetime.now(timezone.utc)
        if last_slot:
            start_date = last_slot.start.date() + timedelta(days=1)
        else:
            start_date = now_utc.date()

        end_date = now_utc.date() + timedelta(days=days_ahead)

        # Генерируем слоты
        slots_created = 0
        current_date = max(start_date, now_utc.date())

        while current_date <= end_date:
            # Проверяем, подходит ли день недели
            weekday = current_date.isoweekday()
            if weekday in schedule.days_of_week:
                # Генерируем слоты для этого дня
                day_slots = self._generate_slots_for_day(
                    schedule.room_id,
                    current_date,
                    schedule.start_time,
                    schedule.end_time,
                )

                # Добавляем слоты, которых еще нет
                for slot in day_slots:
                    existing = await self.db.execute(
                        select(Slot).where(
                            Slot.room_id == slot.room_id,
                            Slot.start == slot.start,
                            Slot.end == slot.end,
                        )
                    )
                    if not existing.scalar_one_or_none():
                        self.db.add(slot)
                        slots_created += 1

            current_date += timedelta(days=1)

        if slots_created > 0:
            await self.db.commit()

        return slots_created

    async def generate_slots_for_all_rooms(self, days_ahead: int = 7) -> dict:
        """
        Генерирует слоты для всех комнат с расписанием.
        Возвращает статистику по генерации.
        """
        # Получаем все расписания
        result = await self.db.execute(select(Schedule))
        schedules = result.scalars().all()

        stats = {}
        for schedule in schedules:
            count = await self.generate_slots_for_room(schedule.room_id, days_ahead)
            stats[str(schedule.room_id)] = count

        return stats

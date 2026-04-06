from datetime import date, datetime, timezone
from typing import List
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.booking import Booking
from src.models.slot import Slot


class SlotService:
    """Сервис для работы со слотами"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_available_slots_optimized(
        self, room_id: UUID, target_date: date
    ) -> List[Slot]:
        """Оптимизированная версия: получаем свободные слоты одним запросом."""
        start_of_day = datetime.combine(
            target_date, datetime.min.time(), tzinfo=timezone.utc
        )
        end_of_day = datetime.combine(
            target_date, datetime.max.time(), tzinfo=timezone.utc
        )
        now_utc = datetime.now(timezone.utc)

        result = await self.db.execute(
            select(Slot)
            .outerjoin(
                Booking, and_(Booking.slot_id == Slot.id, Booking.status == "active")
            )
            .where(
                and_(
                    Slot.room_id == room_id,
                    Slot.start >= start_of_day,
                    Slot.start <= end_of_day,
                    Slot.start >= now_utc,
                    Booking.id.is_(None),
                )
            )
            .order_by(Slot.start)
        )

        slots = result.scalars().all()
        return slots  # ← возвращаем SQLAlchemy объекты

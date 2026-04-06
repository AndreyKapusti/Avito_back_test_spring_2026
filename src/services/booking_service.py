import asyncio
import uuid
from datetime import datetime, timezone
from typing import Tuple
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.booking import Booking
from src.models.slot import Slot
from src.schemas.booking import BookingResponse
from src.services.conference_service import ConferenceService


class BookingService:
    """Сервис для работы с бронированиями"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_booking(
        self, slot_id: UUID, user_id: UUID, create_conference_link: bool = False
    ) -> BookingResponse:
        """
        Создание брони на слот.
        Использует SELECT FOR UPDATE и обработку IntegrityError.
        """
        from sqlalchemy.exc import IntegrityError

        # Блокируем слот для обновления
        result = await self.db.execute(
            select(Slot).where(Slot.id == slot_id).with_for_update()
        )
        slot = result.scalar_one_or_none()

        if not slot:
            raise ValueError("Slot not found")

        # Проверяем, что слот в будущем
        now_utc = datetime.now(timezone.utc)
        if slot.start < now_utc:
            raise ValueError("Cannot book a slot in the past")

        booking_id = uuid.uuid4()

        # Создаем бронь с явным ID
        booking = Booking(
            id=booking_id, slot_id=slot_id, user_id=user_id, status="active"
        )

        if create_conference_link:
            try:
                conference_link = (
                    await ConferenceService.create_conference_link_with_retry(
                        booking.id
                    )
                )
                booking.conference_link = conference_link
            except (asyncio.TimeoutError, Exception) as e:
                # Логируем ошибку, но бронь все равно создаем
                import logging

                logger = logging.getLogger(__name__)
                logger.warning(
                    f"Failed to create conference link for booking {booking.id}: {e}"
                )

        try:
            self.db.add(booking)
            await self.db.commit()
            await self.db.refresh(booking)
            return BookingResponse.model_validate(booking)

        except IntegrityError as e:
            await self.db.rollback()
            # Проверяем, что это нарушение уникального индекса
            if "uq_slot_active_booking" in str(e):
                raise ValueError("Slot is already booked")
            raise

    async def cancel_booking(self, booking_id: UUID, user_id: UUID) -> BookingResponse:
        """
        Отмена брони (идемпотентная операция).
        Пользователь может отменить только свою бронь.
        """
        # Получаем бронь
        result = await self.db.execute(
            select(Booking).where(Booking.id == booking_id).with_for_update()
        )
        booking = result.scalar_one_or_none()

        if not booking:
            raise ValueError("Booking not found")

        # Проверяем, что бронь принадлежит пользователю
        if booking.user_id != user_id:
            raise ValueError("Cannot cancel another user's booking")

        # Если уже отменена, просто возвращаем текущее состояние
        if booking.status == "cancelled":
            return BookingResponse.model_validate(booking)

        # Отменяем бронь
        booking.status = "cancelled"
        booking.cancelled_at = datetime.now(timezone.utc)  # Используем UTC

        await self.db.commit()
        await self.db.refresh(booking)

        return BookingResponse.model_validate(booking)

    async def get_user_bookings(
        self, user_id: UUID, future_only: bool = True
    ) -> list[BookingResponse]:
        """
        Получить брони пользователя.
        Если future_only=True, возвращает только будущие слоты.
        """
        from datetime import datetime, timezone

        from sqlalchemy import select

        query = select(Booking).where(Booking.user_id == user_id)

        if future_only:
            # Только брони на будущие слоты (start >= now)
            now_utc = datetime.now(timezone.utc)
            query = query.join(Slot).where(Slot.start >= now_utc)

        query = query.order_by(Slot.start)

        result = await self.db.execute(query)
        bookings = result.scalars().all()

        return [BookingResponse.model_validate(b) for b in bookings]

    async def get_all_bookings(
        self, page: int = 1, page_size: int = 20
    ) -> Tuple[list[BookingResponse], int]:
        """
        Получить все брони с пагинацией (только для admin).
        """
        # Получаем общее количество
        count_result = await self.db.execute(select(func.count()).select_from(Booking))
        total = count_result.scalar()

        # Получаем брони с пагинацией
        offset = (page - 1) * page_size
        result = await self.db.execute(
            select(Booking)
            .order_by(Booking.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        bookings = result.scalars().all()

        return [BookingResponse.model_validate(b) for b in bookings], total

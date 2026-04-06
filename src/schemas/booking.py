from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import Field

from src.schemas.base import CamelModel


class BookingCreate(CamelModel):
    """Схема для создания брони"""

    slot_id: UUID
    create_conference_link: bool = Field(default=False)


class BookingResponse(CamelModel):
    """Схема ответа с данными брони"""

    id: UUID
    slot_id: UUID
    user_id: UUID
    status: str
    conference_link: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class BookingListResponse(CamelModel):
    """Схема ответа со списком броней"""

    bookings: list[BookingResponse]

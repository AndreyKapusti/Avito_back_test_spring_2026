from datetime import datetime
from uuid import UUID

from src.schemas.base import CamelModel


class SlotResponse(CamelModel):
    """Схема ответа со слотом"""

    id: UUID
    room_id: UUID
    start: datetime
    end: datetime

    class Config:
        from_attributes = True


class SlotListResponse(CamelModel):
    """Схема ответа со списком слотов"""

    slots: list[SlotResponse]

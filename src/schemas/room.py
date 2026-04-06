from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import Field

from src.schemas.base import CamelModel


class RoomCreate(CamelModel):
    """Схема для создания комнаты"""

    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=500)
    capacity: Optional[int] = Field(None, ge=1)


class RoomResponse(CamelModel):
    """Схема ответа с данными комнаты"""

    id: UUID
    name: str
    description: Optional[str] = None
    capacity: Optional[int] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class RoomListResponse(CamelModel):
    """Схема ответа со списком комнат"""

    rooms: list[RoomResponse]

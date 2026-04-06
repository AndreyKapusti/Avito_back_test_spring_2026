from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import Field, field_validator

from src.schemas.base import CamelModel


class ScheduleCreate(CamelModel):
    """Схема для создания расписания"""

    room_id: Optional[str] = Field(None, description="ID комнаты (заполняется из path)")
    days_of_week: list[int] = Field(..., description="Дни недели (1=Пн, 7=Вс)")
    start_time: str = Field(..., pattern=r"^([01]?[0-9]|2[0-3]):[0-5][0-9]$")
    end_time: str = Field(..., pattern=r"^([01]?[0-9]|2[0-3]):[0-5][0-9]$")

    @field_validator("days_of_week")
    @classmethod
    def validate_days(cls, v: list[int]) -> list[int]:
        """Проверяем, что дни недели от 1 до 7"""
        for day in v:
            if day < 1 or day > 7:
                raise ValueError("Days of week must be between 1 and 7")
        return sorted(set(v))  # Убираем дубликаты и сортируем

    @field_validator("end_time")
    @classmethod
    def validate_time_range(cls, v: str, info) -> str:
        """Проверяем, что end_time > start_time"""
        start = info.data.get("start_time")
        if start:
            start_minutes = int(start.split(":")[0]) * 60 + int(start.split(":")[1])
            end_minutes = int(v.split(":")[0]) * 60 + int(v.split(":")[1])
            if end_minutes <= start_minutes:
                raise ValueError("end_time must be after start_time")
        return v


class ScheduleResponse(CamelModel):
    """Схема ответа с данными расписания"""

    id: UUID
    room_id: UUID
    days_of_week: list[int]
    start_time: str
    end_time: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

# src/api/v1/endpoints/schedules.py
from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import require_admin
from src.core.database import get_db
from src.schemas.common import ErrorResponse
from src.schemas.schedule import ScheduleCreate
from src.services.room_service import RoomService
from src.services.schedule_service import ScheduleService

router = APIRouter()


@router.post("/rooms/{roomId}/schedule/create", status_code=status.HTTP_201_CREATED)
async def create_schedule(
    roomId: str = Path(..., description="Идентификатор переговорки"),
    schedule_data: ScheduleCreate = None,
    current_user=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Создать расписание для переговорки.
    Только для admin.
    """
    service = ScheduleService(db)
    room_service = RoomService(db)

    # Проверяем существование комнаты
    room = await room_service.get_room_by_id(roomId)
    if not room:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorResponse(
                error={"code": "ROOM_NOT_FOUND", "message": "Room not found"}
            ).dict(),
        )

    # Добавляем room_id в объект schedule_data
    # ВАЖНО: Используем прямое присваивание, если модель позволяет
    # Если нет - создаем новый объект
    schedule_data.room_id = roomId  # Добавляем поле room_id

    try:
        # Передаем объект schedule_data целиком, а не отдельные параметры
        schedule = await service.create_schedule(schedule_data)
        return {"schedule": schedule}
    except ValueError as e:
        if "already exists" in str(e):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=ErrorResponse(
                    error={"code": "SCHEDULE_EXISTS", "message": str(e)}
                ).dict(),
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error={"code": "INVALID_REQUEST", "message": str(e)}
            ).dict(),
        )

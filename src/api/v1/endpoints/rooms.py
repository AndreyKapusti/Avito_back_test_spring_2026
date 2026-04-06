from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import get_current_user, require_admin
from src.core.database import get_db
from src.schemas.common import ErrorResponse
from src.schemas.room import RoomCreate
from src.services.room_service import RoomService

router = APIRouter()


@router.get("/list")
async def list_rooms(
    current_user=Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    """
    Получить список всех переговорок.
    Доступно для admin и user.
    """
    service = RoomService(db)
    rooms = await service.get_all_rooms()

    return {"rooms": rooms}


@router.post("/create", status_code=status.HTTP_201_CREATED)
async def create_room(
    room_data: RoomCreate,
    current_user=Depends(require_admin),  # Только admin
    db: AsyncSession = Depends(get_db),
):
    """
    Создать новую переговорку.
    Только для admin.
    """
    service = RoomService(db)

    # Проверяем, что переговорка с таким названием не существует
    existing_rooms = await service.get_all_rooms()
    if any(room.name == room_data.name for room in existing_rooms):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorResponse(
                error={
                    "code": "INVALID_REQUEST",
                    "message": f"Room with name '{room_data.name}' already exists",
                }
            ).dict(),
        )

    room = await service.create_room(room_data)
    return {"room": room}

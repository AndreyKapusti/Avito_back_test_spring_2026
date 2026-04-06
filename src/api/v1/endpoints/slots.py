import logging
import time
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import get_current_user
from src.core.database import get_db
from src.schemas.common import ErrorResponse
from src.services.room_service import RoomService
from src.services.slot_service import SlotService

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/rooms/{roomId}/slots/list")
async def list_slots(
    roomId: UUID,
    date: date = Query(..., description="Date in ISO format (YYYY-MM-DD)"),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Получить список доступных слотов для переговорки на конкретную дату.
    Доступны только слоты без активных броней.
    Если у переговорки нет расписания, возвращается пустой список.
    """
    start_time = time.perf_counter()
    user_id = str(current_user.id) if current_user else "unknown"

    logger.info(f"[REQ] user={user_id} | GET /rooms/{roomId}/slots/list | date={date}")
    # Проверяем, существует ли переговорка
    room_service = RoomService(db)
    room = await room_service.get_room_by_id(roomId)

    if not room:
        elapsed_ms = (time.perf_counter() - start_time) * 1000
        logger.warning(
            f"[RESP] user={user_id} | GET /rooms/{roomId}/slots/list | "
            f"status=404 | time={elapsed_ms:.2f}ms | room not found"
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=ErrorResponse(
                error={"code": "ROOM_NOT_FOUND", "message": "Room not found"}
            ).dict(),
        )

    # Получаем доступные слоты
    slot_service = SlotService(db)
    slots = await slot_service.get_available_slots_optimized(roomId, date)

    elapsed_ms = (time.perf_counter() - start_time) * 1000
    logger.info(
        f"[RESP] user={user_id} | GET /rooms/{roomId}/slots/list | "
        f"status=200 | time={elapsed_ms:.2f}ms | slots_count={len(slots)}"
    )

    return {"slots": slots}

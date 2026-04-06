from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import require_admin, require_user
from src.core.database import get_db
from src.models.user import User
from src.schemas.booking import BookingCreate, BookingListResponse
from src.schemas.common import ErrorResponse, Pagination
from src.services.booking_service import BookingService

router = APIRouter()


@router.post("/create", status_code=status.HTTP_201_CREATED)
async def create_booking(
    booking_data: BookingCreate,
    current_user: User = Depends(require_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Создать бронь на слот.
    Только для роли user.
    """
    service = BookingService(db)

    try:
        booking = await service.create_booking(
            slot_id=booking_data.slot_id,
            user_id=current_user.id,
            create_conference_link=booking_data.create_conference_link,
        )
        return {"booking": booking}
    except ValueError as e:
        error_msg = str(e)
        if "Slot not found" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=ErrorResponse(
                    error={"code": "SLOT_NOT_FOUND", "message": error_msg}
                ).dict(),
            )
        elif "already booked" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=ErrorResponse(
                    error={"code": "SLOT_ALREADY_BOOKED", "message": error_msg}
                ).dict(),
            )
        elif "past" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=ErrorResponse(
                    error={"code": "INVALID_REQUEST", "message": error_msg}
                ).dict(),
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=ErrorResponse(
                    error={"code": "INVALID_REQUEST", "message": error_msg}
                ).dict(),
            )


@router.get("/list", response_model=BookingListResponse)
async def list_all_bookings(
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=100),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Получить список всех броней с пагинацией.
    Только для admin.
    """
    service = BookingService(db)
    bookings, total = await service.get_all_bookings(page, pageSize)

    return BookingListResponse(
        bookings=bookings,
        pagination=Pagination(page=page, page_size=pageSize, total=total).dict(),
    )


@router.get("/my", response_model=BookingListResponse)
async def my_bookings(
    current_user: User = Depends(require_user), db: AsyncSession = Depends(get_db)
):
    """
    Получить список броней текущего пользователя.
    Возвращает только брони на будущие слоты.
    Только для user.
    """
    service = BookingService(db)
    bookings = await service.get_user_bookings(
        user_id=current_user.id, future_only=True
    )

    return BookingListResponse(bookings=bookings)


@router.post("/{bookingId}/cancel")
async def cancel_booking(
    bookingId: UUID,
    current_user: User = Depends(require_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Отменить бронь.
    Пользователь может отменить только свою бронь.
    Операция идемпотентна.
    """
    service = BookingService(db)

    try:
        booking = await service.cancel_booking(
            booking_id=bookingId, user_id=current_user.id
        )
        return {"booking": booking}
    except ValueError as e:
        error_msg = str(e)
        if "Booking not found" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=ErrorResponse(
                    error={"code": "BOOKING_NOT_FOUND", "message": error_msg}
                ).dict(),
            )
        elif "Cannot cancel another user's booking" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=ErrorResponse(
                    error={"code": "FORBIDDEN", "message": error_msg}
                ).dict(),
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=ErrorResponse(
                    error={"code": "INVALID_REQUEST", "message": error_msg}
                ).dict(),
            )

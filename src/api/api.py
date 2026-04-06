from fastapi import APIRouter

from src.api.v1.endpoints import auth, bookings, rooms, schedules, slots

api_router = APIRouter()

api_router.include_router(auth.router, prefix="", tags=["Auth"])
api_router.include_router(rooms.router, prefix="/rooms", tags=["Rooms"])
api_router.include_router(schedules.router, prefix="", tags=["Schedules"])
api_router.include_router(slots.router, prefix="", tags=["Slots"])
api_router.include_router(bookings.router, prefix="/bookings", tags=["Bookings"])

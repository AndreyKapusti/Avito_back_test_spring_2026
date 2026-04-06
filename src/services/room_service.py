from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.room import Room
from src.schemas.room import RoomCreate, RoomResponse


class RoomService:
    """Сервис для работы с переговорками"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_room(self, room_data: RoomCreate) -> RoomResponse:
        """Создание новой переговорки"""
        room = Room(
            name=room_data.name,
            description=room_data.description,
            capacity=room_data.capacity,
        )

        self.db.add(room)
        await self.db.commit()
        await self.db.refresh(room)

        return RoomResponse.model_validate(room)

    async def get_all_rooms(self) -> list[RoomResponse]:
        """Получение всех переговорок"""
        result = await self.db.execute(select(Room))
        rooms = result.scalars().all()

        return [RoomResponse.model_validate(room) for room in rooms]

    async def get_room_by_id(self, room_id: UUID) -> Room | None:
        """Получение переговорки по ID"""
        result = await self.db.execute(select(Room).where(Room.id == room_id))
        return result.scalar_one_or_none()

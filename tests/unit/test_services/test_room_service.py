# tests/unit/test_services/test_room_service.py
from uuid import UUID

import pytest

from src.schemas.room import RoomCreate
from src.services.room_service import RoomService


class TestRoomService:
    """Тесты для RoomService"""

    @pytest.mark.asyncio
    async def test_create_room(self, db_session):
        """Тест создания комнаты"""
        service = RoomService(db_session)

        room_data = RoomCreate(
            name="Test Room", description="Test Description", capacity=10
        )

        room = await service.create_room(room_data)

        assert room.id is not None
        assert room.name == "Test Room"
        assert room.description == "Test Description"
        assert room.capacity == 10

    @pytest.mark.asyncio
    async def test_create_room_minimal(self, db_session):
        """Тест создания комнаты только с обязательными полями"""
        service = RoomService(db_session)

        room_data = RoomCreate(name="Minimal Room")

        room = await service.create_room(room_data)

        assert room.id is not None
        assert room.name == "Minimal Room"
        assert room.description is None
        assert room.capacity is None

    @pytest.mark.asyncio
    async def test_get_all_rooms(self, db_session):
        """Тест получения всех комнат"""
        service = RoomService(db_session)

        await service.create_room(RoomCreate(name="Room A"))
        await service.create_room(RoomCreate(name="Room B"))

        rooms = await service.get_all_rooms()

        assert len(rooms) == 2
        names = [r.name for r in rooms]
        assert "Room A" in names
        assert "Room B" in names

    @pytest.mark.asyncio
    async def test_get_room_by_id_found(self, db_session):
        """Тест поиска существующей комнаты"""
        service = RoomService(db_session)

        created = await service.create_room(RoomCreate(name="Find Me"))
        found = await service.get_room_by_id(created.id)

        assert found is not None
        assert found.id == created.id
        assert found.name == "Find Me"

    @pytest.mark.asyncio
    async def test_get_room_by_id_not_found(self, db_session):
        """Тест поиска несуществующей комнаты"""
        service = RoomService(db_session)
        fake_id = UUID("00000000-0000-0000-0000-000000000000")

        room = await service.get_room_by_id(fake_id)

        assert room is None

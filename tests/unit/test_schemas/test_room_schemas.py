# tests/unit/test_schemas/test_room_schemas.py
from uuid import uuid4

import pytest

from src.schemas.room import RoomCreate, RoomResponse


class TestRoomSchemas:
    """Тесты для Pydantic схем комнат"""

    def test_room_create_valid(self):
        """Тест валидной схемы создания комнаты"""
        data = {
            "name": "Conference Room",
            "description": "Big room for meetings",
            "capacity": 20,
        }
        schema = RoomCreate(**data)

        assert schema.name == "Conference Room"
        assert schema.description == "Big room for meetings"
        assert schema.capacity == 20

    def test_room_create_minimal(self):
        """Тест минимальной схемы (только name)"""
        data = {"name": "Small Room"}
        schema = RoomCreate(**data)

        assert schema.name == "Small Room"
        assert schema.description is None
        assert schema.capacity is None

    def test_room_create_empty_name(self):
        """Тест: имя не может быть пустым"""
        with pytest.raises(ValueError):
            RoomCreate(name="")

    def test_room_create_name_too_long(self):
        """Тест: имя не может быть длиннее 255 символов"""
        long_name = "A" * 256
        with pytest.raises(ValueError):
            RoomCreate(name=long_name)

    def test_room_create_negative_capacity(self):
        """Тест: вместимость не может быть отрицательной"""
        with pytest.raises(ValueError):
            RoomCreate(name="Room", capacity=-5)

    def test_room_response(self):
        """Тест схемы ответа"""
        room_id = uuid4()
        data = {"id": room_id, "name": "Test Room"}
        schema = RoomResponse(**data)

        assert schema.id == room_id
        assert schema.name == "Test Room"

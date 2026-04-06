"""
Подготовка тестовых данных для нагрузочного тестирования.
Создает переговорки, расписания и слоты.
"""

import asyncio
import random
import sys
from pathlib import Path

# Добавляем путь к проекту
sys.path.append(str(Path(__file__).parent.parent.parent))

# Windows fix для asyncio
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from src.core.database import AsyncSessionLocal, Base, engine
from src.schemas.room import RoomCreate
from src.schemas.schedule import ScheduleCreate
from src.services.room_service import RoomService
from src.services.schedule_service import ScheduleService


async def create_test_rooms():
    """Создает 50 тестовых переговорок"""
    async with AsyncSessionLocal() as db:
        service = RoomService(db)
        rooms = []

        for i in range(1, 51):
            room_data = RoomCreate(
                name=f"Test Room {i}",
                description=f"Test room {i} for load testing",
                capacity=random.randint(2, 20),
            )
            room = await service.create_room(room_data)
            rooms.append(room)
            print(f"✅ Created room {i}: {room.name}")

        return rooms


async def create_test_schedules(rooms):
    """Создает расписания для всех переговорок"""
    async with AsyncSessionLocal() as db:
        service = ScheduleService(db)

        for room in rooms:
            schedule_data = ScheduleCreate(
                room_id=str(room.id),  # 🔧 Преобразуем UUID в строку
                days_of_week=[1, 2, 3, 4, 5],  # Пн-Пт
                start_time="09:00",
                end_time="18:00",
            )
            try:
                await service.create_schedule(schedule_data)
                print(f"✅ Created schedule for room {room.name}")
            except Exception as e:
                if "already exists" in str(e):
                    print(f"ℹ️ Schedule already exists for room {room.name}")
                else:
                    print(f"⚠️ Error creating schedule for {room.name}: {e}")


async def main():
    """Основная функция подготовки данных"""
    print("=" * 50)
    print("📦 Preparing test data for load testing")
    print("=" * 50)

    # Создаем таблицы
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        print("✅ Tables created")

    # Создаем комнаты
    rooms = await create_test_rooms()

    # Создаем расписания
    await create_test_schedules(rooms)

    print("\n✅ Test data preparation completed!")
    print(f"   Created {len(rooms)} rooms with schedules")
    print("\nNow you can run load test:")
    print("   locust -f tests/load/locustfile.py --host=http://localhost:8080")


if __name__ == "__main__":
    asyncio.run(main())

#!/usr/bin/env python
"""
Утилита для периодической генерации слотов.
Запускается по cron раз в день (например, в 3:00 ночи).
"""
import asyncio
import sys
from pathlib import Path

# Добавляем путь к проекту
sys.path.append(str(Path(__file__).parent.parent.parent))

from src.core.config import settings
from src.core.database import AsyncSessionLocal
from src.services.schedule_service import ScheduleService


async def generate_slots():
    """Генерирует слоты для всех комнат на 7 дней вперед"""
    print("Starting slot generation...")

    async with AsyncSessionLocal() as db:
        service = ScheduleService(db)
        stats = await service.generate_slots_for_all_rooms(
            days_ahead=settings.DEFAULT_SLOTS_LOOKUP_DAYS
        )

        total = sum(stats.values())
        print(f"✅ Generated {total} slots for {len(stats)} rooms")

        for room_id, count in stats.items():
            if count > 0:
                print(f"   - Room {room_id}: {count} new slots")

    print("Slot generation completed")


if __name__ == "__main__":
    asyncio.run(generate_slots())

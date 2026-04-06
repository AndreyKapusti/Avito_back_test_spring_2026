import asyncio
import random
import uuid
from typing import Optional


class ConferenceService:
    """
    Мок-сервис для генерации ссылок на конференции.
    Имитирует поведение внешнего сервиса с возможными сбоями.
    """

    # Конфигурация для симуляции сбоев
    FAILURE_RATE = 0.1  # 10% ошибок (можно менять для тестов)
    TIMEOUT_SECONDS = 2  # Таймаут 2 секунды

    @classmethod
    async def create_conference_link(cls, booking_id: uuid.UUID) -> Optional[str]:
        """
        Создает ссылку на конференцию.
        Может упасть с разными типами ошибок.
        """
        # Симуляция сетевой задержки
        await asyncio.sleep(random.uniform(0.1, 0.5))

        # Симуляция таймаута
        if random.random() < 0.05:  # 5% таймаутов
            raise asyncio.TimeoutError("Conference service timeout")

        # Симуляция ошибки сервера
        if random.random() < cls.FAILURE_RATE:
            raise Exception("Conference service internal error")

        # Успешный ответ
        return f"https://meet.example.com/{booking_id.hex[:8]}"

    @classmethod
    async def create_conference_link_with_retry(
        cls, booking_id: uuid.UUID, max_retries: int = 2
    ) -> Optional[str]:
        """
        Создает ссылку с повторными попытками при временных ошибках.
        """
        for attempt in range(max_retries + 1):
            try:
                return await cls.create_conference_link(booking_id)
            except asyncio.TimeoutError:
                if attempt == max_retries:
                    raise  # Последняя попытка не удалась
                await asyncio.sleep(0.5 * (attempt + 1))  # Экспоненциальная задержка
            except Exception:
                if attempt == max_retries:
                    raise
                # Другие ошибки не ретраим
                raise

        return None

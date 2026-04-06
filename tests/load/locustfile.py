"""
Нагрузочное тестирование сервиса бронирования переговорок.
Запуск: locust -f tests/load/locustfile.py --host=http://localhost:8080
"""

import logging
import random
from datetime import date, timedelta

from locust import HttpUser, between, events, task

logger = logging.getLogger(__name__)


class User(HttpUser):
    """
    Симуляция пользователя сервиса бронирования переговорок.
    """

    wait_time = between(0.5, 1)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.available_slots = {}

    def _remove_slot_from_cache(self, slot_id: str):
        """Удаляет слот из кэша доступных слотов"""
        for room_id in list(self.available_slots.keys()):
            self.available_slots[room_id] = [
                s for s in self.available_slots[room_id] if s["id"] != slot_id
            ]
            if not self.available_slots[room_id]:
                del self.available_slots[room_id]

    def on_start(self):
        """Авторизация при старте"""
        response = self.client.post("/dummyLogin", json={"role": "user"})
        if response.status_code == 200:
            self.token = response.json()["token"]
            self.headers = {"Authorization": f"Bearer {self.token}"}
            self.room_ids = self._get_room_ids()
            self._prepare_dates()
            logger.info(f"User started, rooms: {len(self.room_ids)}")
        else:
            logger.error(f"Failed to login: {response.status_code}")
            self.token = None

    def _get_room_ids(self):
        """Кэшируем список комнат"""
        if not self.token:
            return []

        response = self.client.get("/rooms/list", headers=self.headers)
        if response.status_code == 200:
            rooms = response.json().get("rooms", [])
            return [r["id"] for r in rooms]
        return []

    def _prepare_dates(self):
        """Подготавливаем даты для запросов"""
        today = date.today()
        self.dates = []

        # Будущие даты (следующие 7 дней)
        for i in range(1, 8):
            self.dates.append(today + timedelta(days=i))

        # Прошедшие даты (последние 7 дней)
        for i in range(0, 7):
            self.dates.append(today - timedelta(days=i))

    @task(80)
    def list_available_slots(self):
        """Самый нагруженный эндпоинт"""
        if not self.room_ids or not self.token:
            return

        room_id = random.choice(self.room_ids)
        date_str = random.choice(self.dates).isoformat()

        with self.client.get(
            f"/rooms/{room_id}/slots/list",
            params={"date": date_str},
            headers=self.headers,
            name="/rooms/{roomId}/slots/list",
            catch_response=True,
        ) as response:
            if response.status_code == 200:
                slots = response.json().get("slots", [])
                if slots:
                    self.available_slots[room_id] = slots
                response.success()
            elif response.status_code == 404:
                response.success()
            else:
                response.failure(f"Status code: {response.status_code}")

    @task(10)
    def list_rooms(self):
        """Просмотр списка переговорок"""
        if not self.token:
            return
        self.client.get("/rooms/list", headers=self.headers, name="/rooms/list")

    @task(3)
    def create_booking(self):
        """Создание брони"""
        if not hasattr(self, "available_slots") or not self.available_slots:
            return

        rooms_with_slots = [r for r, slots in self.available_slots.items() if slots]
        if not rooms_with_slots:
            return

        room_id = random.choice(rooms_with_slots)
        slots = self.available_slots[room_id]

        if slots:
            slot = random.choice(slots)
            with self.client.post(
                "/bookings/create",
                headers=self.headers,
                json={"slotId": slot["id"]},  # ← camelCase
                name="/bookings/create",
                catch_response=True,
            ) as response:
                if response.status_code == 201:
                    self._remove_slot_from_cache(slot["id"])
                    response.success()
                elif response.status_code == 409:
                    self._remove_slot_from_cache(slot["id"])
                    response.success()
                else:
                    response.failure(f"Unexpected status: {response.status_code}")

    @task(3)
    def cancel_booking(self):
        """Отмена брони"""
        if not self.token:
            return

        response = self.client.get(
            "/bookings/my",
            headers=self.headers,
            name="/bookings/my (for cancel)",
            catch_response=True,
        )

        if response.status_code == 200:
            bookings = response.json().get("bookings", [])
            active_bookings = [b for b in bookings if b["status"] == "active"]

            if active_bookings:
                booking = random.choice(active_bookings)
                self.client.post(
                    f"/bookings/{booking['id']}/cancel",
                    headers=self.headers,
                    name="/bookings/{bookingId}/cancel",
                )


@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    logger.info("=" * 50)
    logger.info("🚀 Starting load test for Room Booking Service")
    logger.info("=" * 50)


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    stats = environment.runner.stats

    total_requests = stats.total.num_requests
    total_failures = stats.total.num_failures

    logger.info("\n" + "=" * 50)
    logger.info("📊 LOAD TEST RESULTS")
    logger.info("=" * 50)
    logger.info(f"Total requests: {total_requests}")
    if total_requests > 0:
        logger.info(
            f"Failures: {total_failures} ({total_failures/total_requests*100:.2f}%)"
        )
        logger.info(
            f"Success rate: {(total_requests - total_failures)/total_requests*100:.2f}%"
        )

    logger.info("\n🎯 SLI CHECK:")
    logger.info("-" * 40)

    slots_list_stats = stats.get("/rooms/{roomId}/slots/list", "GET")
    if slots_list_stats and slots_list_stats.num_requests > 0:
        p95_slots = slots_list_stats.get_response_time_percentile(0.95)
        if p95_slots < 200:
            logger.info(f"✅ /slots/list P95: {p95_slots:.2f}ms (< 200ms) - PASS")
        else:
            logger.info(f"❌ /slots/list P95: {p95_slots:.2f}ms (> 200ms) - FAIL")

    if total_requests > 0:
        success_rate = (total_requests - total_failures) / total_requests * 100
        if success_rate >= 99.9:
            logger.info(f"✅ Success rate: {success_rate:.2f}% (>= 99.9%) - PASS")
        else:
            logger.info(f"❌ Success rate: {success_rate:.2f}% (< 99.9%) - FAIL")

    logger.info("\n" + "=" * 50)

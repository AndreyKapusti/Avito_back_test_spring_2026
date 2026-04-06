# test_booking_flow.py
import uuid
from datetime import datetime, timedelta, timezone

import requests

BASE_URL = "http://localhost:8080"


def get_token(role):
    resp = requests.post(f"{BASE_URL}/dummyLogin", json={"role": role})
    assert resp.status_code == 200, f"Failed to get token: {resp.text}"
    return resp.json()["token"]


def test_full_booking_flow():
    # 1. Admin создаёт переговорку
    admin_token = get_token("admin")
    room_name = f"E2E Room {uuid.uuid4().hex[:6]}"
    create_room_resp = requests.post(
        f"{BASE_URL}/rooms/create",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": room_name, "description": "E2E test", "capacity": 10},
    )
    assert (
        create_room_resp.status_code == 201
    ), f"Failed to create room: {create_room_resp.text}"
    room_id = create_room_resp.json()["room"]["id"]
    print(f"✓ Room created: {room_id}")

    # 2. Admin создаёт расписание для переговорки (слоты по 30 минут)
    schedule_data = {
        "daysOfWeek": [1],  # Monday
        "startTime": "09:00",
        "endTime": "10:00",
    }
    schedule_resp = requests.post(
        f"{BASE_URL}/rooms/{room_id}/schedule/create",
        headers={"Authorization": f"Bearer {admin_token}"},
        json=schedule_data,
    )

    # Диагностика ошибки
    if schedule_resp.status_code != 201:
        print(f"❌ Schedule creation failed with status {schedule_resp.status_code}")
        print(f"Response body: {schedule_resp.text}")
        print(f"Request data: {schedule_data}")

        # Проверяем возможные причины
        if schedule_resp.status_code == 404:
            print("Room not found - checking if room exists...")
            rooms_resp = requests.get(
                f"{BASE_URL}/rooms/list",
                headers={"Authorization": f"Bearer {admin_token}"},
            )
            print(f"Available rooms: {rooms_resp.text}")
        elif schedule_resp.status_code == 400:
            print(
                "Bad request - possible issues with daysOfWeek (1-7) or time format (HH:MM)"
            )
        elif schedule_resp.status_code == 403:
            print("Forbidden - token might not have admin role")
        elif schedule_resp.status_code == 409:
            print("Schedule already exists for this room")

        assert False, f"Schedule creation failed: {schedule_resp.text}"

    assert schedule_resp.status_code == 201
    print("✓ Schedule created")

    # 3. User получает доступные слоты на ближайший понедельник
    user_token = get_token("user")
    # Находим ближайший понедельник
    today = datetime.now(timezone.utc).date()
    days_ahead = (0 - today.weekday()) % 7  # weekday(): 0=Monday
    if days_ahead == 0:  # Если сегодня понедельник, берем следующую неделю
        days_ahead = 7
    next_monday = today + timedelta(days=days_ahead)
    date_str = next_monday.isoformat()
    print(f"Using date: {date_str}")

    slots_resp = requests.get(
        f"{BASE_URL}/rooms/{room_id}/slots/list",
        headers={"Authorization": f"Bearer {user_token}"},
        params={"date": date_str},
    )
    assert slots_resp.status_code == 200, f"Failed to get slots: {slots_resp.text}"
    slots = slots_resp.json()["slots"]

    if len(slots) == 0:
        print(f"⚠️ No slots available for date {date_str}")
        print(f"Room ID: {room_id}")
        # Проверяем расписание комнаты (если есть эндпоинт для получения)
        print("Trying to get schedule info...")

    assert (
        len(slots) >= 1
    ), f"No slots available, expected at least 1 slot, got {len(slots)}"
    slot_id = slots[0]["id"]
    print(f"✓ Available slots retrieved: {slot_id}")

    # 4. User создаёт бронь на первый слот
    booking_resp = requests.post(
        f"{BASE_URL}/bookings/create",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"slotId": slot_id, "createConferenceLink": False},
    )

    if booking_resp.status_code != 201:
        print(f"❌ Booking creation failed with status {booking_resp.status_code}")
        print(f"Response: {booking_resp.text}")
        assert False, f"Booking creation failed: {booking_resp.text}"

    booking = booking_resp.json()["booking"]
    assert booking["status"] == "active"
    assert booking["slotId"] == slot_id
    print(f"✓ Booking created: {booking['id']}")

    # 5. Проверка, что слот больше не доступен для брони
    slots_after_resp = requests.get(
        f"{BASE_URL}/rooms/{room_id}/slots/list",
        headers={"Authorization": f"Bearer {user_token}"},
        params={"date": date_str},
    )
    assert slots_after_resp.status_code == 200
    available_slots = [s["id"] for s in slots_after_resp.json()["slots"]]
    assert (
        slot_id not in available_slots
    ), f"Slot {slot_id} is still available after booking"
    print("✓ Slot no longer available after booking")

    # 6. Проверка, что у пользователя отображается бронь
    my_bookings_resp = requests.get(
        f"{BASE_URL}/bookings/my", headers={"Authorization": f"Bearer {user_token}"}
    )
    assert my_bookings_resp.status_code == 200
    my_bookings = my_bookings_resp.json()["bookings"]
    assert any(
        b["id"] == booking["id"] for b in my_bookings
    ), f"Booking {booking['id']} not found in user's bookings"
    print("✓ Booking visible in user's bookings")

    print("\n✅ Test PASSED: full booking flow")


if __name__ == "__main__":
    test_full_booking_flow()

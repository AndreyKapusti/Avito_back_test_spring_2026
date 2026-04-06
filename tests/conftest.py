from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.core.config import settings
from src.core.database import Base
from src.core.security import create_access_token, get_password_hash
from src.main import app
from src.models.room import Room
from src.models.slot import Slot
from src.models.user import User

# Используем тестовый PostgreSQL на порту 5433
TEST_DATABASE_URL = "postgresql+psycopg://postgres:postgres@localhost:5433/test_db"


@pytest.fixture(scope="session")
def event_loop():
    """Создает event loop для тестов"""
    import asyncio

    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
async def engine():
    """Создает engine для тестов"""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    await engine.dispose()


@pytest.fixture(scope="function")
async def db_session(engine):
    """Создает чистую БД для каждого теста"""
    async_session = async_sessionmaker(
        engine, expire_on_commit=False, class_=AsyncSession
    )

    async with async_session() as session:
        yield session
        await session.rollback()  # Откатываем изменения после теста


@pytest.fixture(scope="function")
async def async_client(db_session):
    """Создает AsyncClient с поддержкой сессии БД"""

    # Переопределяем зависимость для получения сессии
    async def override_get_db():
        yield db_session

    from src.core.database import get_db

    # Подменяем зависимость
    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client

    # Очищаем overrides после теста
    app.dependency_overrides.clear()


@pytest.fixture
async def admin_token(db_session):
    """Создает токен для admin пользователя"""
    # Создаем admin пользователя если его нет
    result = await db_session.execute(
        select(User).where(User.email == settings.ADMIN_EMAIL)
    )
    admin = result.scalar_one_or_none()

    if not admin:
        admin = User(
            id=uuid4(),
            email=settings.ADMIN_EMAIL,
            hashed_password=get_password_hash("admin123"),
            role="admin",
        )
        db_session.add(admin)
        await db_session.commit()
        await db_session.refresh(admin)

    token = create_access_token(
        data={"user_id": str(admin.id), "role": "admin", "email": admin.email}
    )
    return token


@pytest.fixture
async def user_token(db_session):
    """Создает токен для обычного пользователя"""
    # Создаем тестового пользователя
    user = User(
        id=uuid4(),
        email="testuser@example.com",
        hashed_password=get_password_hash("testpass123"),
        role="user",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    token = create_access_token(
        data={"user_id": str(user.id), "role": "user", "email": user.email}
    )
    return token


@pytest.fixture
async def test_user(db_session):
    """Создает тестового пользователя"""
    user = User(
        id=uuid4(),
        email="existing@example.com",
        hashed_password=get_password_hash("password123"),
        role="user",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def test_room(db_session):
    """Создает тестовую комнату"""
    room = Room(name="Test Conference Room")
    db_session.add(room)
    await db_session.commit()
    await db_session.refresh(room)
    return room


@pytest.fixture
async def test_slot(db_session, test_room):
    """Создает тестовый слот"""
    slot = Slot(
        id=uuid4(),
        room_id=test_room.id,
        start=datetime.now(timezone.utc) + timedelta(days=1),
        end=datetime.now(timezone.utc) + timedelta(days=1, hours=1),
    )
    db_session.add(slot)
    await db_session.commit()
    await db_session.refresh(slot)
    return slot


@pytest.fixture
async def admin_auth_client(async_client, admin_token):
    """Клиент с авторизацией admin"""
    async_client.headers.update({"Authorization": f"Bearer {admin_token}"})
    return async_client


@pytest.fixture
async def user_auth_client(async_client, user_token):
    """Клиент с авторизацией user"""
    async_client.headers.update({"Authorization": f"Bearer {user_token}"})
    return async_client


@pytest.fixture
async def test_booking(user_auth_client, test_slot):
    """Создает тестовое бронирование"""
    response = await user_auth_client.post(
        "/bookings/create",
        json={"slot_id": str(test_slot.id), "create_conference_link": False},
    )
    assert response.status_code == 201
    return response.json()["booking"]

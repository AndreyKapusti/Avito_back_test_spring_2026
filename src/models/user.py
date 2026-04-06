import uuid

from sqlalchemy import Column, DateTime, Enum, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from src.core.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(
        String(255), nullable=True
    )  # nullable для тестовых пользователей
    role = Column(
        Enum("admin", "user", name="user_role"), nullable=False, default="user"
    )
    created_at = Column(DateTime(timezone=True), server_default=func.now())

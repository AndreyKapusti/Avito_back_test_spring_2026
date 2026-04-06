from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import EmailStr

from src.schemas.base import CamelModel


class User(CamelModel):
    id: UUID
    email: EmailStr
    role: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

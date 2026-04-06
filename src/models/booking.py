import uuid

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from src.core.database import Base


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        # Частичный уникальный индекс: только для active броней
        Index(
            "uq_slot_active_booking",
            "slot_id",
            postgresql_where=("status = 'active'"),
            unique=True,
        ),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slot_id = Column(
        UUID(as_uuid=True), ForeignKey("slots.id", ondelete="CASCADE"), nullable=False
    )
    user_id = Column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status = Column(
        Enum("active", "cancelled", name="booking_status"),
        nullable=False,
        default="active",
    )
    conference_link = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    cancelled_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    slot = relationship("Slot", back_populates="booking")
    user = relationship("User", backref="bookings")

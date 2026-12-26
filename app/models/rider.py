
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    UniqueConstraint,
)
from app.database import Base


class Rider(Base):
    __tablename__ = "riders"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        unique=True,
    )

    capacity = Column(Integer, nullable=False, default=2)

    active_orders = Column(Integer, nullable=False, default=0)

    is_available = Column(Boolean, nullable=False, default=True)

    is_online = Column(Boolean, nullable=False, default=False)

    last_location_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

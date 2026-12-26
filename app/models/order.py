
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    Column,
    Integer,
    String,
    Numeric,
    DateTime,
    ForeignKey,
    JSON,
    Enum as SQLAlchemyEnum,
    UniqueConstraint,
    Float,
)

from app.database import Base


class OrderStatus(str, Enum):
    PLACED = "PLACED"
    ACCEPTED = "ACCEPTED"
    READY = "READY"
    PICKED_UP = "PICKED_UP"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


class Order(Base):
    __tablename__ = "orders"

    __table_args__ = (
        UniqueConstraint(
            "customer_id",
            "idempotency_key",
            name="uq_customer_idempotency_key",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    customer_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    restaurant_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    rider_id = Column(
    Integer,
    ForeignKey("riders.id"),
    nullable=True,
    index=True,
)

    delivery_latitude = Column(Float, nullable=False)

    delivery_longitude = Column(Float, nullable=False)

    items = Column(JSON, nullable=False)

    total = Column(Numeric(10, 2), nullable=False)

    status = Column(
        SQLAlchemyEnum(
            OrderStatus,
            native_enum=False,
            values_callable=lambda enum_cls: [
                item.value for item in enum_cls
            ],
        ),
        default=OrderStatus.PLACED,
        nullable=False,
    )

    idempotency_key = Column(String(255), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    

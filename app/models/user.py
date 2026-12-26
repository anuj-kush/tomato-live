
import enum


from sqlalchemy import Boolean, Column, DateTime, Enum, Integer, String, Float, func
from app.database import Base


class UserRole(str, enum.Enum):
    CUSTOMER = "customer"
    RESTAURANT = "restaurant"
    RIDER = "rider"
    ADMIN = "admin"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    full_name = Column(String(100), nullable=False)

    email = Column(
        String(255),
        unique=True,
        index=True,
        nullable=False
    )

    password_hash = Column(String(255), nullable=False)

    role = Column(
        Enum(
            UserRole,
            values_callable=lambda enum_cls: [
                item.value for item in enum_cls
            ],
            native_enum=False
        ),
        default=UserRole.CUSTOMER,
        nullable=False
    )

    is_active = Column(Boolean, default=True, nullable=False)

    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

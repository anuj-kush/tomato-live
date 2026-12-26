
from decimal import Decimal
from enum import Enum
from typing import List

from pydantic import BaseModel, Field


class OrderItemCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    quantity: int = Field(gt=0)
    unit_price: Decimal = Field(gt=0)


class OrderCreate(BaseModel):
    restaurant_id: int = Field(gt=0)
    items: List[OrderItemCreate] = Field(min_length=1)
    delivery_latitude: float = Field(ge=-90, le=90)
    delivery_longitude: float = Field(ge=-180, le=180)


class OrderResponse(BaseModel):
    id: int
    status: str
    total: Decimal


class OrderStatusUpdate(str, Enum):
    ACCEPTED = "ACCEPTED"
    READY = "READY"
    PICKED_UP = "PICKED_UP"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


class OrderStatusRequest(BaseModel):
    status: OrderStatusUpdate

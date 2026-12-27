from datetime import datetime, timezone
from decimal import Decimal
import json
import time

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.dependencies import get_current_user
from app.models import (
    Order,
    OrderStatus,
    Payment,
    Rider,
    User,
    UserRole,
)
from app.redis_client import redis_client
from app.schemas.order import OrderCreate, OrderResponse, OrderStatusRequest
from app.services.eta_service import calculate_eta
from app.workers.dispatch_worker import dispatch_order


router = APIRouter(
    prefix="/api/orders",
    tags=["Orders"],
)


@router.post("", response_model=OrderResponse, status_code=201)
def create_order(
    order_data: OrderCreate,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=1,
        max_length=255,
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Only customers can create orders.
    if current_user.role != UserRole.CUSTOMER:
        raise HTTPException(
            status_code=403,
            detail="Only customers can create orders",
        )

    # Check whether this request was already processed.
    existing_order = db.query(Order).filter(
        Order.customer_id == current_user.id,
        Order.idempotency_key == idempotency_key,
    ).first()

    if existing_order:
        return OrderResponse(
            id=existing_order.id,
            status=existing_order.status.value,
            total=existing_order.total,
        )

    # Verify that the restaurant exists and is active.
    restaurant = db.query(User).filter(
        User.id == order_data.restaurant_id,
        User.role == UserRole.RESTAURANT,
        User.is_active.is_(True),
    ).first()

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found",
        )

    # Calculate total on the server.
    total = sum(
        (
            item.unit_price * item.quantity
            for item in order_data.items
        ),
        Decimal("0.00"),
    )

    order = Order(
        customer_id=current_user.id,
        restaurant_id=restaurant.id,
        delivery_latitude=order_data.delivery_latitude,
        delivery_longitude=order_data.delivery_longitude,
        items=[
            {
                "name": item.name,
                "quantity": item.quantity,
                "unit_price": str(item.unit_price),
            }
            for item in order_data.items
        ],
        total=total,
        status=OrderStatus.PLACED,
        idempotency_key=idempotency_key,
    )

    try:
        db.add(order)
        db.commit()
        db.refresh(order)

    except IntegrityError:
        db.rollback()

        # Another simultaneous request may have created it.
        existing_order = db.query(Order).filter(
            Order.customer_id == current_user.id,
            Order.idempotency_key == idempotency_key,
        ).first()

        if existing_order:
            return OrderResponse(
                id=existing_order.id,
                status=existing_order.status.value,
                total=existing_order.total,
            )

        raise HTTPException(
            status_code=409,
            detail="Could not create order due to a database conflict",
        )

    return OrderResponse(
        id=order.id,
        status=order.status.value,
        total=order.total,
    )


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    # Customers can see their own orders.
    # Restaurants can see orders assigned to them.
    # Admins can see all orders.
    if current_user.role == UserRole.CUSTOMER:
        allowed = order.customer_id == current_user.id
    elif current_user.role == UserRole.RESTAURANT:
        allowed = order.restaurant_id == current_user.id
    else:
        allowed = current_user.role == UserRole.ADMIN

    if not allowed:
        raise HTTPException(
            status_code=403,
            detail="You are not allowed to view this order",
        )

    return OrderResponse(
        id=order.id,
        status=order.status.value,
        total=order.total,
    )


@router.post("/{order_id}/status")
def update_order_status(
    order_id: int,
    status_data: OrderStatusRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Lock the order while updating it.
    order = (
        db.query(Order)
        .filter(Order.id == order_id)
        .with_for_update()
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    rider = None

    # Check who is allowed to update the order.
    if current_user.role == UserRole.RESTAURANT:
        if order.restaurant_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="Not your order",
            )

        allowed_transitions = {
            OrderStatus.PLACED: [
                OrderStatus.ACCEPTED,
                OrderStatus.CANCELLED,
            ],
            OrderStatus.ACCEPTED: [
                OrderStatus.READY,
                OrderStatus.CANCELLED,
            ],
        }

    elif current_user.role == UserRole.RIDER:
        # Verify that this rider is assigned to the order.
        rider = (
            db.query(Rider)
            .filter(
                Rider.user_id == current_user.id,
                Rider.id == order.rider_id,
            )
            .with_for_update()
            .first()
        )

        if not rider:
            raise HTTPException(
                status_code=403,
                detail="You are not assigned to this order",
            )

        if order.status == OrderStatus.READY:
            allowed_transitions = {
                OrderStatus.READY: [
                    OrderStatus.PICKED_UP,
                ]
            }
        elif order.status == OrderStatus.PICKED_UP:
            allowed_transitions = {
                OrderStatus.PICKED_UP: [
                    OrderStatus.DELIVERED,
                ]
            }
        else:
            raise HTTPException(
                status_code=403,
                detail="Invalid rider action",
            )

    elif current_user.role == UserRole.CUSTOMER:
        # Customers can cancel only their own orders.
        if order.customer_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="You can only cancel your own order",
            )

        allowed_transitions = {
            OrderStatus.PLACED: [
                OrderStatus.CANCELLED,
            ]
        }

        if order.status != OrderStatus.PLACED:
            raise HTTPException(
                status_code=400,
                detail="You can only cancel an order before restaurant acceptance",
            )

        if status_data.status.value != OrderStatus.CANCELLED.value:
            raise HTTPException(
                status_code=403,
                detail="Customers can only cancel orders",
            )


        

    elif current_user.role == UserRole.ADMIN:
        allowed_transitions = {
            OrderStatus.PLACED: [
                OrderStatus.ACCEPTED,
                OrderStatus.CANCELLED,
            ],
            OrderStatus.ACCEPTED: [
                OrderStatus.READY,
                OrderStatus.CANCELLED,
            ],
            OrderStatus.READY: [
                OrderStatus.PICKED_UP,
                OrderStatus.CANCELLED,
            ],
            OrderStatus.PICKED_UP: [
                OrderStatus.DELIVERED,
            ],
        }

    else:
        raise HTTPException(
            status_code=403,
            detail="You cannot update this order",
        )

    # Validate the requested transition.
    allowed = allowed_transitions.get(order.status, [])
    new_status = OrderStatus(status_data.status.value)

    if new_status not in allowed:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Invalid status transition from "
                f"{order.status.value} to {new_status.value}"
            ),
        )

    # An order can only be accepted after successful payment.
    if new_status == OrderStatus.ACCEPTED:
        successful_payment = db.query(Payment).filter(
            Payment.order_id == order.id,
            Payment.status == "SUCCESS",
        ).first()

        if not successful_payment:
            raise HTTPException(
                status_code=409,
                detail="Order cannot be accepted before payment succeeds",
            )

    # Release rider capacity when the order is delivered.
    if new_status == OrderStatus.DELIVERED:
        if rider is None:
            rider = (
                db.query(Rider)
                .filter(Rider.id == order.rider_id)
                .with_for_update()
                .first()
            )

        if not rider:
            raise HTTPException(
                status_code=409,
                detail="Assigned rider profile not found",
            )

        if rider.active_orders > 0:
            rider.active_orders -= 1

        # Make rider available if capacity allows.
        rider.is_available = (
            rider.is_online
            and rider.active_orders < rider.capacity
        )

    order.status = new_status

    db.commit()
    db.refresh(order)

    # Start automatic rider dispatch when the order is READY.
    if new_status == OrderStatus.READY:
        dispatch_order.delay(order.id)

    return {
        "id": order.id,
        "status": order.status.value,
        "message": "Order status updated successfully",
    }


@router.get("/{order_id}/track")
def track_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    # Check access permissions.
    allowed = (
        current_user.role == UserRole.ADMIN
        or (
            current_user.role == UserRole.CUSTOMER
            and order.customer_id == current_user.id
        )
        or (
            current_user.role == UserRole.RESTAURANT
            and order.restaurant_id == current_user.id
        )
        or (
            current_user.role == UserRole.RIDER
            and db.query(Rider).filter(
                Rider.user_id == current_user.id,
                Rider.id == order.rider_id,
            ).first() is not None
        )
    )

    if not allowed:
        raise HTTPException(
            status_code=403,
            detail="Access denied",
        )

    # Keep this generator nested so it can use the validated order_id.
    def event_stream():
        stream_db = SessionLocal()

        try:
            while True:
                current_order = (
                    stream_db.query(Order)
                    .filter(Order.id == order_id)
                    .first()
                )

                if not current_order:
                    break

                rider_location = None
                eta = None

                if current_order.rider_id is not None:
                    rider_record = (
                        stream_db.query(Rider)
                        .filter(Rider.id == current_order.rider_id)
                        .first()
                    )

                    if rider_record and rider_record.last_location_at:
                        last_update = rider_record.last_location_at

                        if last_update.tzinfo is None:
                            last_update = last_update.replace(
                                tzinfo=timezone.utc
                            )

                        location_age = (
                            datetime.now(timezone.utc) - last_update
                        ).total_seconds()

                        # Only expose a rider location updated in the last 60s.
                        if 0 <= location_age <= 60:
                            position = redis_client.geopos(
                                "riders:locations",
                                str(current_order.rider_id),
                            )

                            if position and position[0]:
                                rider_location = {
                                    "longitude": float(position[0][0]),
                                    "latitude": float(position[0][1]),
                                }

                if rider_location:
                    eta = calculate_eta(
                        rider_latitude=rider_location["latitude"],
                        rider_longitude=rider_location["longitude"],
                        delivery_latitude=current_order.delivery_latitude,
                        delivery_longitude=current_order.delivery_longitude,
                    )

                data = {
                    "order_id": current_order.id,
                    "status": current_order.status.value,
                    "rider_id": current_order.rider_id,
                    "rider_location": rider_location,
                    "eta": eta,
                }

                yield f"data: {json.dumps(data)}\n\n"
                yield ": heartbeat\n\n"

                if current_order.status in [
                    OrderStatus.DELIVERED,
                    OrderStatus.CANCELLED,
                ]:
                    break

                time.sleep(3)

        finally:
            stream_db.close()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )

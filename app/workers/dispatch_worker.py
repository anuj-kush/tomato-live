from datetime import datetime, timedelta, timezone

from app.celery_app import celery_app
from app.database import SessionLocal
from app.models import Order, OrderStatus, User, UserRole, RiderOffer
from app.services.dispatch import find_available_nearby_riders
from app.services.offer_service import create_rider_offer


@celery_app.task(name="dispatch_order")
def dispatch_order(order_id: int, excluded_rider_ids=None):
    excluded_rider_ids = excluded_rider_ids or []

    db = SessionLocal()

    try:
        order = (
    db.query(Order)
    .filter(Order.id == order_id)
    .with_for_update()
    .first()
)
        pending_offer = db.query(RiderOffer).filter(
    RiderOffer.order_id == order_id,
    RiderOffer.status == "PENDING",
).first()

        if pending_offer:
            return {
        "message": "An active rider offer already exists",
        "offer_id": pending_offer.id,
    }

        if not order:
            return {"message": "Order not found"}

        if order.status != OrderStatus.READY:
            return {"message": "Order is not READY"}

        if order.rider_id is not None:
            return {"message": "Order already assigned"}

        restaurant = db.query(User).filter(
            User.id == order.restaurant_id,
            User.role == UserRole.RESTAURANT,
        ).first()

        if not restaurant:
            return {"message": "Restaurant not found"}

        if restaurant.latitude is None or restaurant.longitude is None:
            return {"message": "Restaurant coordinates missing"}

        nearby_riders = find_available_nearby_riders(
            db=db,
            longitude=restaurant.longitude,
            latitude=restaurant.latitude,
            radius_km=5,
            limit=20,
        )

        for candidate in nearby_riders:
            rider_id = candidate["rider_id"]

            if rider_id in excluded_rider_ids:
                continue

            existing_offer = db.query(RiderOffer).filter(
                RiderOffer.order_id == order_id,
                RiderOffer.rider_id == rider_id,
            ).first()

            if existing_offer:
                continue

            offer = create_rider_offer(
                db=db,
                order_id=order_id,
                rider_id=rider_id,
            )

            check_offer_expiry.apply_async(
                args=[order_id, offer.id, excluded_rider_ids + [rider_id]],
                countdown=30,
            )

            return {
                "message": "Rider offer created",
                "order_id": order_id,
                "rider_id": rider_id,
                "offer_id": offer.id,
            }

        return {"message": "No eligible riders available"}

    finally:
        db.close()


@celery_app.task(name="check_offer_expiry")
def check_offer_expiry(order_id: int, offer_id: int, excluded_rider_ids):
    db = SessionLocal()

    try:
        offer = db.query(RiderOffer).filter(
            RiderOffer.id == offer_id
        ).with_for_update().first()

        if not offer:
            return {"message": "Offer not found"}

        if offer.status != "PENDING":
            return {"message": "Offer already handled"}

        now = datetime.now(timezone.utc)
        expires_at = offer.expires_at

        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at > now:
            return {"message": "Offer has not expired"}

        offer.status = "EXPIRED"
        db.commit()

    finally:
        db.close()

    dispatch_order.delay(order_id, excluded_rider_ids)

    return {"message": "Offer expired; trying next rider"}
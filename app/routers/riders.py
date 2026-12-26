
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timezone

from app.models import Order, OrderStatus, order, rider
from app.schemas.rider import RiderLocationUpdate
from app.redis_client import redis_client
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User, UserRole, Rider, RiderOffer

router = APIRouter(
    prefix="/api/riders",
    tags=["Riders"],
)


@router.get("/{rider_id}/offers")
def get_rider_offers(
    rider_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Only riders and admins can access offers
    if current_user.role not in [UserRole.RIDER, UserRole.ADMIN]:
        raise HTTPException(
            status_code=403,
            detail="Only riders can view rider offers",
        )

    rider = db.query(Rider).filter(
        Rider.id == rider_id
    ).first()

    if not rider:
        raise HTTPException(
            status_code=404,
            detail="Rider not found",
        )

    # A rider can only view their own offers
    if (
        current_user.role == UserRole.RIDER
        and rider.user_id != current_user.id
    ):
        raise HTTPException(
            status_code=403,
            detail="You cannot view another rider's offers",
        )

    offers = (
        db.query(RiderOffer)
        .filter(RiderOffer.rider_id == rider_id)
        .order_by(RiderOffer.created_at.desc())
        .all()
    )

    return {
        "rider_id": rider_id,
        "total_offers": len(offers),
        "offers": [
            {
                "id": offer.id,
                "order_id": offer.order_id,
                "status": offer.status,
                "expires_at": offer.expires_at,
                "created_at": offer.created_at,
            }
            for offer in offers
        ],
    }

@router.post("/{rider_id}/location")
def update_rider_location(
    rider_id: int,
    location: RiderLocationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != UserRole.RIDER:
        raise HTTPException(
            status_code=403,
            detail="Only riders can update their location",
        )

    rider = db.query(Rider).filter(
        Rider.id == rider_id
    ).first()

    if not rider:
        raise HTTPException(
            status_code=404,
            detail="Rider not found",
        )

    if rider.user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot update another rider's location",
        )

    # Store coordinates in Redis GEO
    redis_client.geoadd(
        "riders:locations",
        (location.longitude, location.latitude, rider_id),
    )

    # Update rider availability information in PostgreSQL
    rider.is_online = True
    rider.last_location_at = datetime.now(timezone.utc)

    db.commit()

    return {
        "message": "Rider location updated successfully",
        "rider_id": rider_id,
        "latitude": location.latitude,
        "longitude": location.longitude,
    }

@router.post("/{rider_id}/offers/{offer_id}/accept")
def accept_rider_offer(
    rider_id: int,
    offer_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != UserRole.RIDER:
        raise HTTPException(403, "Only riders can accept offers")

    rider = (
        db.query(Rider)
        .filter(Rider.id == rider_id)
        .with_for_update()
        .first()
    )

    if not rider:
        raise HTTPException(404, "Rider not found")

    if rider.user_id != current_user.id:
        raise HTTPException(403, "You cannot accept another rider's offer")

    offer = (
        db.query(RiderOffer)
        .filter(
            RiderOffer.id == offer_id,
            RiderOffer.rider_id == rider_id,
        )
        .with_for_update()
        .first()
    )

    if not offer:
        raise HTTPException(404, "Offer not found")

    if offer.status != "PENDING":
        raise HTTPException(400, "Offer is no longer pending")

    now = datetime.now(timezone.utc)

    expires_at = offer.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= now:
        offer.status = "EXPIRED"
        db.commit()
        raise HTTPException(400, "Offer has expired")

    order = (
        db.query(Order)
        .filter(Order.id == offer.order_id)
        .with_for_update()
        .first()
    )

    if not order:
        raise HTTPException(404, "Order not found")

    if order.rider_id is not None:
        raise HTTPException(409, "Order already assigned")

    if rider.active_orders >= rider.capacity:
        raise HTTPException(409, "Rider capacity reached")

    if not rider.is_online or not rider.is_available:
        raise HTTPException(409, "Rider is not available")

    if not rider.last_location_at:
        raise HTTPException(409, "Rider location is unavailable")

    last_location = rider.last_location_at
    if last_location.tzinfo is None:
        last_location = last_location.replace(tzinfo=timezone.utc)

    if (now - last_location).total_seconds() > 60:
        raise HTTPException(409, "Rider location is outdated")

    if order.status != OrderStatus.READY:
        raise HTTPException(409, "Order is not ready for dispatch")

    # Assign order to rider
    updated = (
        db.query(Order)
        .filter(
        Order.id == order.id,
        Order.rider_id.is_(None),
        Order.status == OrderStatus.READY,
    )
        .update(
        {"rider_id": rider.id},
        synchronize_session=False,
    )
)

    if updated != 1:
        db.rollback()
        raise HTTPException(
        status_code=409,
        detail="Order has already been assigned or is no longer ready",
    )

    offer.status = "ACCEPTED"
    rider.active_orders += 1

    if rider.active_orders >= rider.capacity:
        rider.is_available = False

    # Reject other pending offers for this order
    (
        db.query(RiderOffer)
        .filter(
            RiderOffer.order_id == order.id,
            RiderOffer.id != offer.id,
            RiderOffer.status == "PENDING",
        )
        .update(
            {"status": "REJECTED"},
            synchronize_session=False,
        )
    )

    db.commit()

    return {
        "message": "Delivery offer accepted successfully",
        "order_id": order.id,
        "rider_id": rider.id,
        "offer_id": offer.id,
        "offer_status": offer.status,
    }

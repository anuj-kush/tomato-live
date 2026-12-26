
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.database import engine
from app.models import Order, Rider, RiderOffer


with Session(engine) as db:
    order = db.query(Order).filter(Order.id == 2).first()
    rider = db.query(Rider).filter(Rider.id == 1).first()

    if not order:
        print("Order 2 not found.")
        raise SystemExit(1)

    if not rider:
        print("Rider 1 not found.")
        raise SystemExit(1)

    if order.rider_id is not None:
        print("Order is already assigned.")
        raise SystemExit(1)

    existing_offer = (
        db.query(RiderOffer)
        .filter(
            RiderOffer.order_id == order.id,
            RiderOffer.rider_id == rider.id,
            RiderOffer.status == "PENDING",
        )
        .first()
    )

    if existing_offer:
        print("Pending offer already exists.")
        print("Offer ID:", existing_offer.id)
    else:
        offer = RiderOffer(
            order_id=order.id,
            rider_id=rider.id,
            status="PENDING",
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
        )

        db.add(offer)
        db.commit()
        db.refresh(offer)

        print("Test offer created successfully.")
        print("Order ID:", order.id)
        print("Rider ID:", rider.id)
        print("Offer ID:", offer.id)

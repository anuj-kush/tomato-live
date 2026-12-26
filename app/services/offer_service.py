
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import RiderOffer


def create_rider_offer(
    db: Session,
    order_id: int,
    rider_id: int,
):
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=30)

    offer = RiderOffer(
        order_id=order_id,
        rider_id=rider_id,
        status="PENDING",
        expires_at=expires_at,
    )

    db.add(offer)
    db.commit()
    db.refresh(offer)

    return offer

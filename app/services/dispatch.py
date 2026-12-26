
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import Rider
from app.redis_client import redis_client


def find_available_nearby_riders(
    db: Session,
    longitude: float,
    latitude: float,
    radius_km: float = 5,
    limit: int = 10,
):
    # Find geographically nearby riders
    results = redis_client.georadius(
        "riders:locations",
        longitude,
        latitude,
        radius_km,
        unit="km",
        withdist=True,
        sort="ASC",
        count=limit,
    )

    if not results:
        return []

    cutoff_time = datetime.now(timezone.utc) - timedelta(seconds=60)

    available_riders = []

    for rider_id, distance in results:
        rider = (
            db.query(Rider)
            .filter(Rider.id == int(rider_id))
            .first()
        )

        if not rider:
            continue

        # Check online status
        if not rider.is_online:
            continue

        # Check availability
        if not rider.is_available:
            continue

        # Check delivery capacity
        if rider.active_orders >= rider.capacity:
            continue

        # Check location freshness
        if not rider.last_location_at:
            continue

        last_update = rider.last_location_at

        if last_update.tzinfo is None:
            last_update = last_update.replace(tzinfo=timezone.utc)

        if last_update < cutoff_time:
            continue

        available_riders.append({
            "rider_id": rider.id,
            "distance_km": round(float(distance), 2),
            "active_orders": rider.active_orders,
            "capacity": rider.capacity,
        })

    return available_riders

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app.models import User, UserRole, Rider
from app.security import hash_password
from app.services.dispatch import find_available_nearby_riders


def create_rider(
    db_session,
    email,
    is_online=True,
    is_available=True,
    active_orders=0,
    capacity=2,
    last_location_at=None,
):
    user = User(
        full_name="Test Rider",
        email=email,
        password_hash=hash_password("RiderPass123"),
        role=UserRole.RIDER,
        is_active=True,
    )

    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    rider = Rider(
        user_id=user.id,
        is_online=is_online,
        is_available=is_available,
        active_orders=active_orders,
        capacity=capacity,
        last_location_at=last_location_at,
    )

    db_session.add(rider)
    db_session.commit()
    db_session.refresh(rider)

    return rider


def test_find_nearby_available_rider(db_session):
    rider = create_rider(
        db_session,
        "nearby@example.com",
        last_location_at=datetime.now(timezone.utc),
    )

    redis_results = [(str(rider.id).encode(), 1.25)]

    with patch(
        "app.services.dispatch.redis_client.georadius",
        return_value=redis_results,
    ):
        results = find_available_nearby_riders(
            db_session,
            longitude=77.2090,
            latitude=28.6139,
        )

    assert len(results) == 1
    assert results[0]["rider_id"] == rider.id
    assert results[0]["distance_km"] == 1.25


def test_exclude_offline_rider(db_session):
    rider = create_rider(
        db_session,
        "offline@example.com",
        is_online=False,
        last_location_at=datetime.now(timezone.utc),
    )

    with patch(
        "app.services.dispatch.redis_client.georadius",
        return_value=[(str(rider.id).encode(), 1.0)],
    ):
        results = find_available_nearby_riders(
            db_session, 77.2090, 28.6139
        )

    assert results == []


def test_exclude_unavailable_rider(db_session):
    rider = create_rider(
        db_session,
        "unavailable@example.com",
        is_available=False,
        last_location_at=datetime.now(timezone.utc),
    )

    with patch(
        "app.services.dispatch.redis_client.georadius",
        return_value=[(str(rider.id).encode(), 1.0)],
    ):
        results = find_available_nearby_riders(
            db_session, 77.2090, 28.6139
        )

    assert results == []


def test_exclude_rider_at_full_capacity(db_session):
    rider = create_rider(
        db_session,
        "capacity@example.com",
        active_orders=2,
        capacity=2,
        last_location_at=datetime.now(timezone.utc),
    )

    with patch(
        "app.services.dispatch.redis_client.georadius",
        return_value=[(str(rider.id).encode(), 1.0)],
    ):
        results = find_available_nearby_riders(
            db_session, 77.2090, 28.6139
        )

    assert results == []


def test_exclude_stale_location(db_session):
    rider = create_rider(
        db_session,
        "stale@example.com",
        last_location_at=datetime.now(timezone.utc) - timedelta(seconds=90),
    )

    with patch(
        "app.services.dispatch.redis_client.georadius",
        return_value=[(str(rider.id).encode(), 1.0)],
    ):
        results = find_available_nearby_riders(
            db_session, 77.2090, 28.6139
        )

    assert results == []


def test_exclude_rider_without_location_timestamp(db_session):
    rider = create_rider(
        db_session,
        "no-location@example.com",
        last_location_at=None,
    )

    with patch(
        "app.services.dispatch.redis_client.georadius",
        return_value=[(str(rider.id).encode(), 1.0)],
    ):
        results = find_available_nearby_riders(
            db_session, 77.2090, 28.6139
        )

    assert results == []


def test_no_nearby_riders(db_session):
    with patch(
        "app.services.dispatch.redis_client.georadius",
        return_value=[],
    ):
        results = find_available_nearby_riders(
            db_session, 77.2090, 28.6139
        )

    assert results == []

def test_nearest_riders_are_returned_first(db_session):
    rider1 = create_rider(
        db_session,
        "nearest1@example.com",
        last_location_at=datetime.now(timezone.utc),
    )
    rider2 = create_rider(
        db_session,
        "nearest2@example.com",
        last_location_at=datetime.now(timezone.utc),
    )

    redis_results = [
        (str(rider1.id).encode(), 1.0),
        (str(rider2.id).encode(), 3.0),
    ]

    with patch(
        "app.services.dispatch.redis_client.georadius",
        return_value=redis_results,
    ) as mock_geo:
        results = find_available_nearby_riders(
            db_session,
            longitude=77.2090,
            latitude=28.6139,
            radius_km=5,
            limit=2,
        )

    assert results[0]["distance_km"] == 1.0
    assert results[1]["distance_km"] == 3.0

    mock_geo.assert_called_once_with(
        "riders:locations",
        77.2090,
        28.6139,
        5,
        unit="km",
        withdist=True,
        sort="ASC",
        count=2,
    )


def test_dispatch_limit_is_passed_to_redis(db_session):
    with patch(
        "app.services.dispatch.redis_client.georadius",
        return_value=[],
    ) as mock_geo:
        find_available_nearby_riders(
            db_session,
            longitude=77.2090,
            latitude=28.6139,
            limit=3,
        )

    assert mock_geo.call_args.kwargs["count"] == 3
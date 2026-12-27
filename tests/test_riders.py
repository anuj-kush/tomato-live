from unittest.mock import patch

from app.models import User, UserRole, Rider
from app.security import hash_password


def create_test_rider(db_session):
    user = User(
        full_name="Test Rider",
        email="rider@example.com",
        password_hash=hash_password("RiderPass123"),
        role=UserRole.RIDER,
        is_active=True,
    )

    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    rider = Rider(
        user_id=user.id,
        capacity=2,
        active_orders=0,
        is_available=True,
        is_online=False,
    )

    db_session.add(rider)
    db_session.commit()
    db_session.refresh(rider)

    return user, rider


def login_rider(client):
    response = client.post(
        "/api/auth/login",
        json={
            "email": "rider@example.com",
            "password": "RiderPass123",
        },
    )

    assert response.status_code == 200
    return response.json()["access_token"]


def test_rider_can_update_own_location(client, db_session):
    user, rider = create_test_rider(db_session)
    token = login_rider(client)

    with patch("app.routers.riders.redis_client.geoadd") as mock_geoadd:
        response = client.post(
            f"/api/riders/{rider.id}/location",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "latitude": 28.6139,
                "longitude": 77.2090,
            },
        )

    assert response.status_code == 200
    assert response.json()["rider_id"] == rider.id
    assert response.json()["latitude"] == 28.6139
    assert response.json()["longitude"] == 77.2090

    mock_geoadd.assert_called_once_with(
        "riders:locations",
        (77.2090, 28.6139, rider.id),
    )

    db_session.refresh(rider)
    assert rider.is_online is True
    assert rider.last_location_at is not None


def test_customer_cannot_update_rider_location(client, db_session):
    user, rider = create_test_rider(db_session)

    customer_response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Customer",
            "email": "customer-rider-test@example.com",
            "password": "CustomerPass123",
        },
    )

    token = customer_response.json()["access_token"]

    response = client.post(
        f"/api/riders/{rider.id}/location",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "latitude": 28.6139,
            "longitude": 77.2090,
        },
    )

    assert response.status_code == 403


def test_rider_cannot_update_another_riders_location(client, db_session):
    user, rider = create_test_rider(db_session)

    another_user = User(
        full_name="Another Rider",
        email="another-rider@example.com",
        password_hash=hash_password("RiderPass123"),
        role=UserRole.RIDER,
        is_active=True,
    )

    db_session.add(another_user)
    db_session.commit()
    db_session.refresh(another_user)

    another_rider = Rider(
        user_id=another_user.id,
        capacity=2,
        active_orders=0,
        is_available=True,
        is_online=False,
    )

    db_session.add(another_rider)
    db_session.commit()

    token = login_rider(client)

    response = client.post(
        f"/api/riders/{another_rider.id}/location",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "latitude": 28.6139,
            "longitude": 77.2090,
        },
    )

    assert response.status_code == 403


def test_rider_location_validation(client, db_session):
    user, rider = create_test_rider(db_session)
    token = login_rider(client)

    response = client.post(
        f"/api/riders/{rider.id}/location",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "latitude": 200,
            "longitude": 300,
        },
    )

    assert response.status_code == 422


def test_location_update_for_unknown_rider(client, db_session):
    user, rider = create_test_rider(db_session)
    token = login_rider(client)

    response = client.post(
        "/api/riders/99999/location",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "latitude": 28.6139,
            "longitude": 77.2090,
        },
    )

    assert response.status_code == 404
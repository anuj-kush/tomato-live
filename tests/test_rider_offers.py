
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from app.models import (
    User,
    UserRole,
    Rider,
    RiderOffer,
    Order,
    OrderStatus,
)


def create_offer_test_data(db_session):
    customer = User(
        full_name="Test Customer",
        email="customer_offer@test.com",
        password_hash="test_hash",
        role=UserRole.CUSTOMER,
    )

    restaurant = User(
        full_name="Test Restaurant",
        email="restaurant_offer@test.com",
        password_hash="test_hash",
        role=UserRole.RESTAURANT,
    )

    rider_user = User(
        full_name="Test Rider",
        email="rider_offer@test.com",
        password_hash="test_hash",
        role=UserRole.RIDER,
    )

    db_session.add_all([customer, restaurant, rider_user])
    db_session.commit()

    rider = Rider(
        user_id=rider_user.id,
        capacity=2,
        active_orders=0,
        is_available=True,
        is_online=True,
        last_location_at=datetime.now(timezone.utc),
    )

    db_session.add(rider)
    db_session.commit()

    order = Order(
        customer_id=customer.id,
        restaurant_id=restaurant.id,
        delivery_latitude=28.6139,
        delivery_longitude=77.2090,
        items=[{"name": "Pizza", "quantity": 1}],
        total=Decimal("200.00"),
        status=OrderStatus.READY,
        idempotency_key="offer-test-order-1",
    )

    db_session.add(order)
    db_session.commit()

    offer = RiderOffer(
        order_id=order.id,
        rider_id=rider.id,
        status="PENDING",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=1),
    )

    db_session.add(offer)
    db_session.commit()

    return rider_user, rider, order, offer


def get_rider_token(client, rider_user):
    from app.security import create_access_token

    return create_access_token(
        user_id=rider_user.id,
        role=rider_user.role.value,
    )


def test_rider_can_accept_valid_offer(client, db_session):
    rider_user, rider, order, offer = create_offer_test_data(db_session)

    token = get_rider_token(client, rider_user)

    with patch("app.routers.riders.redis_client"):
        response = client.post(
            f"/api/riders/{rider.id}/offers/{offer.id}/accept",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 200
    assert response.json()["offer_status"] == "ACCEPTED"

    db_session.refresh(order)
    db_session.refresh(rider)
    db_session.refresh(offer)

    assert order.rider_id == rider.id
    assert offer.status == "ACCEPTED"
    assert rider.active_orders == 1


def test_rider_cannot_accept_expired_offer(client, db_session):
    rider_user, rider, order, offer = create_offer_test_data(db_session)

    offer.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()

    token = get_rider_token(client, rider_user)

    response = client.post(
        f"/api/riders/{rider.id}/offers/{offer.id}/accept",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Offer has expired"

    db_session.refresh(offer)
    assert offer.status == "EXPIRED"


def test_rider_cannot_accept_non_pending_offer(client, db_session):
    rider_user, rider, order, offer = create_offer_test_data(db_session)

    offer.status = "REJECTED"
    db_session.commit()

    token = get_rider_token(client, rider_user)

    response = client.post(
        f"/api/riders/{rider.id}/offers/{offer.id}/accept",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Offer is no longer pending"


def test_rider_cannot_accept_already_assigned_order(client, db_session):
    rider_user, rider, order, offer = create_offer_test_data(db_session)

    order.rider_id = 999
    db_session.commit()

    token = get_rider_token(client, rider_user)

    response = client.post(
        f"/api/riders/{rider.id}/offers/{offer.id}/accept",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Order already assigned"


def test_rider_cannot_accept_offer_when_capacity_reached(client, db_session):
    rider_user, rider, order, offer = create_offer_test_data(db_session)

    rider.active_orders = rider.capacity
    db_session.commit()

    token = get_rider_token(client, rider_user)

    response = client.post(
        f"/api/riders/{rider.id}/offers/{offer.id}/accept",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Rider capacity reached"


def test_offline_rider_cannot_accept_offer(client, db_session):
    rider_user, rider, order, offer = create_offer_test_data(db_session)

    rider.is_online = False
    db_session.commit()

    token = get_rider_token(client, rider_user)

    response = client.post(
        f"/api/riders/{rider.id}/offers/{offer.id}/accept",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Rider is not available"


def test_rider_with_stale_location_cannot_accept_offer(client, db_session):
    rider_user, rider, order, offer = create_offer_test_data(db_session)

    rider.last_location_at = datetime.now(timezone.utc) - timedelta(seconds=90)
    db_session.commit()

    token = get_rider_token(client, rider_user)

    response = client.post(
        f"/api/riders/{rider.id}/offers/{offer.id}/accept",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Rider location is outdated"


def test_customer_cannot_accept_rider_offer(client, db_session):
    rider_user, rider, order, offer = create_offer_test_data(db_session)

    customer = db_session.query(User).filter(
        User.email == "customer_offer@test.com"
    ).first()

    token = get_rider_token(client, customer)

    response = client.post(
        f"/api/riders/{rider.id}/offers/{offer.id}/accept",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Only riders can accept offers"

from unittest.mock import patch
from decimal import Decimal

from app.models import User, UserRole, Payment
from app.security import hash_password


def register_customer(client, email="customer@example.com"):
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Customer",
            "email": email,
            "password": "TestPass123",
        },
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def create_restaurant(db_session):
    restaurant = User(
        full_name="Test Restaurant",
        email="restaurant@example.com",
        password_hash=hash_password("RestaurantPass123"),
        role=UserRole.RESTAURANT,
        is_active=True,
    )
    db_session.add(restaurant)
    db_session.commit()
    db_session.refresh(restaurant)
    return restaurant


def login_restaurant(client):
    response = client.post(
        "/api/auth/login",
        json={
            "email": "restaurant@example.com",
            "password": "RestaurantPass123",
        },
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def create_order(client, token, restaurant_id, key="order-key-001"):
    return client.post(
        "/api/orders",
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": key,
        },
        json={
            "restaurant_id": restaurant_id,
            "items": [
                {
                    "name": "Burger",
                    "quantity": 2,
                    "unit_price": "100.00",
                },
                {
                    "name": "Fries",
                    "quantity": 1,
                    "unit_price": "50.00",
                },
            ],
            "delivery_latitude": 28.6139,
            "delivery_longitude": 77.2090,
        },
    )


def setup_order(client, db_session):
    customer_token = register_customer(client)
    restaurant = create_restaurant(db_session)
    return customer_token, restaurant


def test_create_order(client, db_session):
    token, restaurant = setup_order(client, db_session)

    response = create_order(client, token, restaurant.id)

    assert response.status_code == 201
    assert response.json()["status"] == "PLACED"
    assert Decimal(str(response.json()["total"])) == Decimal("250.00")


def test_order_idempotency(client, db_session):
    token, restaurant = setup_order(client, db_session)

    first = create_order(client, token, restaurant.id, "same-key")
    second = create_order(client, token, restaurant.id, "same-key")

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]


def test_missing_idempotency_key(client, db_session):
    token, restaurant = setup_order(client, db_session)

    response = client.post(
        "/api/orders",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "restaurant_id": restaurant.id,
            "items": [
                {
                    "name": "Burger",
                    "quantity": 1,
                    "unit_price": "100.00",
                }
            ],
            "delivery_latitude": 28.6139,
            "delivery_longitude": 77.2090,
        },
    )

    assert response.status_code == 422


def test_invalid_restaurant(client):
    token = register_customer(client)

    response = create_order(client, token, 99999)

    assert response.status_code == 404


def test_invalid_order_data(client):
    token = register_customer(client)

    response = client.post(
        "/api/orders",
        headers={
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": "invalid-order-key",
        },
        json={
            "restaurant_id": 1,
            "items": [],
            "delivery_latitude": 200,
            "delivery_longitude": 500,
        },
    )

    assert response.status_code == 422


def test_get_order(client, db_session):
    token, restaurant = setup_order(client, db_session)

    created = create_order(client, token, restaurant.id)
    order_id = created.json()["id"]

    response = client.get(
        f"/api/orders/{order_id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["id"] == order_id


def test_order_not_found(client):
    token = register_customer(client)

    response = client.get(
        "/api/orders/99999",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404


def test_customer_cannot_accept_order(client, db_session):
    token, restaurant = setup_order(client, db_session)

    created = create_order(client, token, restaurant.id)

    response = client.post(
        f"/api/orders/{created.json()['id']}/status",
        headers={"Authorization": f"Bearer {token}"},
        json={"status": "ACCEPTED"},
    )

    assert response.status_code == 403


def test_accept_order_requires_successful_payment(client, db_session):
    customer_token, restaurant = setup_order(client, db_session)

    created = create_order(client, customer_token, restaurant.id)
    order_id = created.json()["id"]

    payment = Payment(
        order_id=order_id,
        provider_payment_id="pending-payment-001",
        amount=Decimal("250.00"),
        status="PENDING",
    )
    db_session.add(payment)
    db_session.commit()

    restaurant_token = login_restaurant(client)

    response = client.post(
        f"/api/orders/{order_id}/status",
        headers={"Authorization": f"Bearer {restaurant_token}"},
        json={"status": "ACCEPTED"},
    )

    assert response.status_code == 409


def test_accept_order_after_successful_payment(client, db_session):
    customer_token, restaurant = setup_order(client, db_session)

    created = create_order(client, customer_token, restaurant.id)
    order_id = created.json()["id"]

    payment = Payment(
        order_id=order_id,
        provider_payment_id="success-payment-001",
        amount=Decimal("250.00"),
        status="SUCCESS",
    )
    db_session.add(payment)
    db_session.commit()

    restaurant_token = login_restaurant(client)

    response = client.post(
        f"/api/orders/{order_id}/status",
        headers={"Authorization": f"Bearer {restaurant_token}"},
        json={"status": "ACCEPTED"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ACCEPTED"


def test_invalid_status_transition(client, db_session):
    customer_token, restaurant = setup_order(client, db_session)

    created = create_order(client, customer_token, restaurant.id)
    order_id = created.json()["id"]

    restaurant_token = login_restaurant(client)

    response = client.post(
        f"/api/orders/{order_id}/status",
        headers={"Authorization": f"Bearer {restaurant_token}"},
        json={"status": "DELIVERED"},
    )

    assert response.status_code == 400

def test_customer_can_cancel_own_order(client, db_session):
    customer_token, restaurant = setup_order(client, db_session)

    created = create_order(client, customer_token, restaurant.id)
    order_id = created.json()["id"]

    response = client.post(
        f"/api/orders/{order_id}/status",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={"status": "CANCELLED"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"


def test_restaurant_cannot_access_another_restaurants_order(client, db_session):
    customer_token, restaurant = setup_order(client, db_session)

    created = create_order(client, customer_token, restaurant.id)
    order_id = created.json()["id"]

    another_restaurant = User(
        full_name="Another Restaurant",
        email="another-restaurant@example.com",
        password_hash=hash_password("RestaurantPass123"),
        role=UserRole.RESTAURANT,
        is_active=True,
    )
    db_session.add(another_restaurant)
    db_session.commit()

    another_restaurant_token = client.post(
        "/api/auth/login",
        json={
            "email": "another-restaurant@example.com",
            "password": "RestaurantPass123",
        },
    ).json()["access_token"]

    response = client.get(
        f"/api/orders/{order_id}",
        headers={"Authorization": f"Bearer {another_restaurant_token}"},
    )

    assert response.status_code == 403

def test_customer_cannot_cancel_accepted_order(client, db_session):
    customer_token, restaurant = setup_order(client, db_session)

    created = create_order(client, customer_token, restaurant.id)
    order_id = created.json()["id"]

    payment = Payment(
        order_id=order_id,
        provider_payment_id="accepted-order-payment",
        amount=Decimal("250.00"),
        status="SUCCESS",
    )
    db_session.add(payment)
    db_session.commit()

    restaurant_token = login_restaurant(client)

    accepted = client.post(
        f"/api/orders/{order_id}/status",
        headers={"Authorization": f"Bearer {restaurant_token}"},
        json={"status": "ACCEPTED"},
    )
    assert accepted.status_code == 200

    cancelled = client.post(
        f"/api/orders/{order_id}/status",
        headers={"Authorization": f"Bearer {customer_token}"},
        json={"status": "CANCELLED"},
    )

    assert cancelled.status_code == 400

def test_restaurant_can_mark_order_ready(client, db_session):
    customer_token, restaurant = setup_order(client, db_session)

    created = create_order(client, customer_token, restaurant.id)
    order_id = created.json()["id"]

    payment = Payment(
        order_id=order_id,
        provider_payment_id="ready-order-payment",
        amount=Decimal("250.00"),
        status="SUCCESS",
    )
    db_session.add(payment)
    db_session.commit()

    restaurant_token = login_restaurant(client)

    accepted = client.post(
        f"/api/orders/{order_id}/status",
        headers={"Authorization": f"Bearer {restaurant_token}"},
        json={"status": "ACCEPTED"},
    )
    assert accepted.status_code == 200

    with patch("app.routers.orders.dispatch_order.delay") as mock_dispatch:
        ready = client.post(
            f"/api/orders/{order_id}/status",
            headers={"Authorization": f"Bearer {restaurant_token}"},
            json={"status": "READY"},
        )

        assert ready.status_code == 200
        assert ready.json()["status"] == "READY"
        mock_dispatch.assert_called_once_with(order_id)
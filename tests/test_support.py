
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from app.models import User, UserRole, Order, OrderStatus
from app.security import create_access_token
from app.services.support_service import classify_order_delay


def create_support_order(db_session):
    customer = User(
        full_name="Support Customer",
        email="support_customer@test.com",
        password_hash="test_hash",
        role=UserRole.CUSTOMER,
    )

    restaurant = User(
        full_name="Support Restaurant",
        email="support_restaurant@test.com",
        password_hash="test_hash",
        role=UserRole.RESTAURANT,
    )

    db_session.add_all([customer, restaurant])
    db_session.commit()

    now = datetime.now(timezone.utc)

    order = Order(
        customer_id=customer.id,
        restaurant_id=restaurant.id,
        delivery_latitude=28.6139,
        delivery_longitude=77.2090,
        items=[{"name": "Pizza", "quantity": 1}],
        total=Decimal("200.00"),
        status=OrderStatus.PLACED,
        idempotency_key="support-test-order",
        created_at=now,
        updated_at=now,
    )

    db_session.add(order)
    db_session.commit()

    return customer, order


def get_support_headers(customer):
    token = create_access_token(
        user_id=customer.id,
        role=customer.role.value,
    )

    return {"Authorization": f"Bearer {token}"}


def test_customer_can_get_order_support_details(client, db_session):
    customer, order = create_support_order(db_session)

    response = client.get(
        f"/api/support/orders/{order.id}",
        headers=get_support_headers(customer),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Order support details retrieved"
    assert data["support"]["order_id"] == order.id
    assert data["support"]["status"] == "PLACED"
    assert data["support"]["total"] == "200.00"
    assert data["support"]["rider_assigned"] is False
    assert data["support"]["delay_classification"] == "ON_TRACK"


def test_customer_cannot_access_another_customers_order(client, db_session):
    customer, order = create_support_order(db_session)

    another_customer = User(
        full_name="Another Customer",
        email="another_support_customer@test.com",
        password_hash="test_hash",
        role=UserRole.CUSTOMER,
    )

    db_session.add(another_customer)
    db_session.commit()

    response = client.get(
        f"/api/support/orders/{order.id}",
        headers=get_support_headers(another_customer),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"


def test_support_details_order_not_found(client, db_session):
    customer, order = create_support_order(db_session)

    response = client.get(
        "/api/support/orders/99999",
        headers=get_support_headers(customer),
    )

    assert response.status_code == 404


def test_customer_can_chat_with_ai_support(client, db_session):
    customer, order = create_support_order(db_session)

    with patch(
        "app.routers.support.generate_support_reply",
        return_value="Your order is currently being processed.",
    ) as mock_ai:

        response = client.post(
            f"/api/support/orders/{order.id}/chat",
            headers=get_support_headers(customer),
            json={"message": "Where is my order?"},
        )

    assert response.status_code == 200

    data = response.json()

    assert data["order_id"] == order.id
    assert data["customer_message"] == "Where is my order?"
    assert data["reply"] == "Your order is currently being processed."

    mock_ai.assert_called_once()


def test_ai_support_handles_gemini_failure(client, db_session):
    customer, order = create_support_order(db_session)

    with patch(
        "app.routers.support.generate_support_reply",
        side_effect=Exception("Gemini unavailable"),
    ):

        response = client.post(
            f"/api/support/orders/{order.id}/chat",
            headers=get_support_headers(customer),
            json={"message": "Where is my order?"},
        )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "AI support is temporarily unavailable"
    )


def test_chat_rejects_empty_message(client, db_session):
    customer, order = create_support_order(db_session)

    response = client.post(
        f"/api/support/orders/{order.id}/chat",
        headers=get_support_headers(customer),
        json={"message": ""},
    )

    assert response.status_code == 422


def test_chat_order_not_found(client, db_session):
    customer, order = create_support_order(db_session)

    response = client.post(
        "/api/support/orders/99999/chat",
        headers=get_support_headers(customer),
        json={"message": "Where is my order?"},
    )

    assert response.status_code == 404


def test_placed_order_with_long_wait_is_possible_delay(db_session):
    customer, order = create_support_order(db_session)

    order.created_at = datetime.now(timezone.utc) - timedelta(minutes=20)

    assert classify_order_delay(order) == "POSSIBLE_DELAY"


def test_ready_order_with_long_wait_is_possible_delay(db_session):
    customer, order = create_support_order(db_session)

    order.status = OrderStatus.READY
    order.created_at = datetime.now(timezone.utc) - timedelta(minutes=15)

    assert classify_order_delay(order) == "POSSIBLE_DELAY"


def test_delivered_order_has_no_delay(db_session):
    customer, order = create_support_order(db_session)

    order.status = OrderStatus.DELIVERED
    order.created_at = datetime.now(timezone.utc) - timedelta(hours=2)

    assert classify_order_delay(order) == "NO_DELAY"


def test_cancelled_order_is_classified_correctly(db_session):
    customer, order = create_support_order(db_session)

    order.status = OrderStatus.CANCELLED

    assert classify_order_delay(order) == "CANCELLED"


def test_recent_order_is_on_track(db_session):
    customer, order = create_support_order(db_session)

    order.created_at = datetime.now(timezone.utc) - timedelta(minutes=5)

    assert classify_order_delay(order) == "ON_TRACK"

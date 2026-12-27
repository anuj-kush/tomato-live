
import hashlib
import hmac
import json
import time
from decimal import Decimal

from app.config import settings
from app.models import User, UserRole, Order, OrderStatus, Payment


def create_payment_order(db_session):
    customer = User(
        full_name="Payment Customer",
        email="payment_customer@test.com",
        password_hash="test_hash",
        role=UserRole.CUSTOMER,
    )

    restaurant = User(
        full_name="Payment Restaurant",
        email="payment_restaurant@test.com",
        password_hash="test_hash",
        role=UserRole.RESTAURANT,
    )

    db_session.add_all([customer, restaurant])
    db_session.commit()

    order = Order(
        customer_id=customer.id,
        restaurant_id=restaurant.id,
        delivery_latitude=28.6139,
        delivery_longitude=77.2090,
        items=[{"name": "Pizza", "quantity": 1}],
        total=Decimal("200.00"),
        status=OrderStatus.PLACED,
        idempotency_key="payment-test-order",
    )

    db_session.add(order)
    db_session.commit()

    return order


def create_signature(raw_body, timestamp=None):
    if timestamp is None:
        timestamp = str(int(time.time()))
    else:
        timestamp = str(timestamp)

    signed_payload = timestamp.encode() + b"." + raw_body

    signature = hmac.new(
        settings.WEBHOOK_SECRET.encode(),
        signed_payload,
        hashlib.sha256,
    ).hexdigest()

    return f"t={timestamp},v1={signature}"


def send_webhook(client, payload, timestamp=None):
    raw_body = json.dumps(payload).encode()

    signature = create_signature(raw_body, timestamp)

    return client.post(
        "/api/payments/webhook",
        content=raw_body,
        headers={
            "Payment-Signature": signature,
            "Content-Type": "application/json",
        },
    )


def test_missing_payment_signature(client):
    response = client.post(
        "/api/payments/webhook",
        json={"payment_id": "pay_1"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Missing payment signature"


def test_invalid_payment_signature(client):
    response = client.post(
        "/api/payments/webhook",
        content=b'{"payment_id":"pay_1"}',
        headers={
            "Payment-Signature": "t=1234567890,v1=invalid",
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 400


def test_expired_webhook_timestamp(client):
    payload = {
        "payment_id": "pay_expired",
        "order_id": 1,
        "amount": "200.00",
        "status": "SUCCESS",
    }

    old_timestamp = int(time.time()) - 600

    response = send_webhook(
        client,
        payload,
        timestamp=old_timestamp,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Webhook timestamp expired"


def test_successful_payment_webhook(client, db_session):
    order = create_payment_order(db_session)

    payload = {
        "payment_id": "pay_success_1",
        "order_id": order.id,
        "amount": "200.00",
        "status": "SUCCESS",
    }

    response = send_webhook(client, payload)

    assert response.status_code == 200
    assert response.json()["message"] == "Payment processed successfully"
    assert response.json()["payment_status"] == "SUCCESS"

    payment = db_session.query(Payment).filter(
        Payment.provider_payment_id == "pay_success_1"
    ).first()

    assert payment is not None
    assert payment.status == "SUCCESS"
    assert payment.amount == Decimal("200.00")


def test_duplicate_payment_webhook(client, db_session):
    order = create_payment_order(db_session)

    payload = {
        "payment_id": "pay_duplicate_1",
        "order_id": order.id,
        "amount": "200.00",
        "status": "SUCCESS",
    }

    first_response = send_webhook(client, payload)
    second_response = send_webhook(client, payload)

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    assert second_response.json()["message"] == "Payment already processed"

    payments = db_session.query(Payment).filter(
        Payment.provider_payment_id == "pay_duplicate_1"
    ).all()

    assert len(payments) == 1


def test_payment_amount_mismatch(client, db_session):
    order = create_payment_order(db_session)

    payload = {
        "payment_id": "pay_wrong_amount",
        "order_id": order.id,
        "amount": "500.00",
        "status": "SUCCESS",
    }

    response = send_webhook(client, payload)

    assert response.status_code == 400
    assert response.json()["detail"] == "Payment amount mismatch"


def test_invalid_payment_status(client, db_session):
    order = create_payment_order(db_session)

    payload = {
        "payment_id": "pay_invalid_status",
        "order_id": order.id,
        "amount": "200.00",
        "status": "PENDING",
    }

    response = send_webhook(client, payload)

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid payment status"


def test_payment_order_not_found(client):
    payload = {
        "payment_id": "pay_missing_order",
        "order_id": 99999,
        "amount": "200.00",
        "status": "SUCCESS",
    }

    response = send_webhook(client, payload)

    assert response.status_code == 404
    assert response.json()["detail"] == "Order not found"


def test_failed_payment_is_recorded(client, db_session):
    order = create_payment_order(db_session)

    payload = {
        "payment_id": "pay_failed_1",
        "order_id": order.id,
        "amount": "200.00",
        "status": "FAILED",
    }

    response = send_webhook(client, payload)

    assert response.status_code == 200
    assert response.json()["payment_status"] == "FAILED"

    payment = db_session.query(Payment).filter(
        Payment.provider_payment_id == "pay_failed_1"
    ).first()

    assert payment is not None
    assert payment.status == "FAILED"


def test_missing_payment_fields(client):
    response = send_webhook(
        client,
        {"payment_id": "pay_missing_fields"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Missing payment fields"

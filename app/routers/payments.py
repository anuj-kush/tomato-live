import hashlib
import hmac
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Order, OrderStatus, Payment

router = APIRouter(
    prefix="/api/payments",
    tags=["Payments"],
)


@router.post("/webhook")
async def payment_webhook(
    request: Request,
    db: Session = Depends(get_db),
):
    signature_header = request.headers.get("Payment-Signature")

    if not signature_header:
        raise HTTPException(400, "Missing payment signature")

    parts = dict(
        item.split("=", 1)
        for item in signature_header.split(",")
        if "=" in item
    )

    timestamp = parts.get("t")
    received_signature = parts.get("v1")

    if not timestamp or not received_signature:
        raise HTTPException(400, "Invalid signature format")

    try:
        timestamp_int = int(timestamp)
    except ValueError:
        raise HTTPException(400, "Invalid timestamp")

    if abs(time.time() - timestamp_int) > 300:
        raise HTTPException(400, "Webhook timestamp expired")

    raw_body = await request.body()

    signed_payload = timestamp.encode() + b"." + raw_body

    expected_signature = hmac.new(
        settings.WEBHOOK_SECRET.encode(),
        signed_payload,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(
        expected_signature,
        received_signature,
    ):
        raise HTTPException(400, "Invalid payment signature")

    try:
        import json
        payload = json.loads(raw_body)
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(400, "Invalid JSON payload")

    event_id = payload.get("payment_id")
    order_id = payload.get("order_id")
    amount = payload.get("amount")
    status = payload.get("status")

    if not all([event_id, order_id, amount, status]):
        raise HTTPException(400, "Missing payment fields")

    if status not in ["SUCCESS", "FAILED"]:
        raise HTTPException(400, "Invalid payment status")

    existing = db.query(Payment).filter(
        Payment.provider_payment_id == str(event_id)
    ).first()

    if existing:
        return {
            "message": "Payment already processed",
            "payment_id": existing.id,
        }

    order = (
        db.query(Order)
        .filter(Order.id == order_id)
        .with_for_update()
        .first()
    )

    if not order:
        raise HTTPException(404, "Order not found")

    from decimal import Decimal, InvalidOperation

    try:
        payment_amount = Decimal(str(amount))
    except (InvalidOperation, ValueError):
        raise HTTPException(400, "Invalid payment amount")

    if payment_amount != order.total:
        raise HTTPException(400, "Payment amount mismatch")

    payment = Payment(
        order_id=order.id,
        provider_payment_id=str(event_id),
        amount=payment_amount,
        status=status,
    )

    db.add(payment)

    if status == "SUCCESS":
        if order.status != OrderStatus.PLACED:
            raise HTTPException(409, "Order cannot be paid in its current status")


    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(409, "Payment processing conflict")

    return {
        "message": "Payment processed successfully",
        "payment_id": event_id,
        "order_status": order.status.value,
        "payment_status": status,
    }
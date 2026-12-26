from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from app.services.support_service import generate_support_reply
from app.database import get_db
from app.models import Order, User, UserRole
from app.dependencies import get_current_user
from app.services.support_service import get_order_support_details

router = APIRouter(prefix="/api/support", tags=["AI Support"])
class SupportMessage(BaseModel):
    message: str = Field(min_length=1, max_length=1000)

@router.get("/orders/{order_id}")
def order_support(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.customer_id == current_user.id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    return {
        "message": "Order support details retrieved",
        "support": get_order_support_details(order)
    }

@router.post("/orders/{order_id}/chat")
def chat_with_support(
    order_id: int,
    request: SupportMessage,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.customer_id == current_user.id
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    try:
        reply = generate_support_reply(order, request.message)
        return {
            "order_id": order_id,
            "customer_message": request.message,
            "reply": reply
        }
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="AI support is temporarily unavailable"
        )
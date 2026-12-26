
from fastapi import FastAPI

from app.config import settings
from app.database import Base, engine
from app.routers import riders
from app.models import User
from app.routers import auth
from app.routers import orders
from app.models import User, Order
from app.routers import payments
from app.routers import support

Base.metadata.create_all(bind=engine)


app = FastAPI(
    title=settings.APP_NAME,
    description="Tomato Live - Order Dispatch and Tracking Backend",
    version="1.0.0"
)
app.include_router(orders.router)
app.include_router(auth.router)
app.include_router(riders.router)
app.include_router(payments.router)
app.include_router(support.router)

@app.get("/")
def home():
    return {
        "message": "Welcome to Tomato Live API",
        "status": "running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }

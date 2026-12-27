
from celery import Celery
from app.config import settings

celery_app = Celery(
    "tomato_live",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=["app.workers.dispatch_worker"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    broker_use_ssl={
        "ssl_cert_reqs": "required",
    },
    redis_backend_use_ssl={
        "ssl_cert_reqs": "required",
    },
)

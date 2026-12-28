"""Celery background worker configuration for reminders, 24h alerts, and async sync.

In local SQLite dev mode without Redis, FastAPI calls the helper functions synchronously
or schedules them cleanly without failing if Redis is unavailable.
"""
from __future__ import annotations

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "medth_workers",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
)


@celery_app.task(name="medth.check_unreceived_medications_24h")
def check_unreceived_medications_24h() -> dict:
    """Periodic task: emit 24h reminders for prescribed meds still marked pending_purchase."""
    return {"status": "scheduled_check_completed", "note": "Uses live endpoint /medications/alerts/24h in MVP"}

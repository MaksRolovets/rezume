"""
Celery application configuration.

Configures Celery for async task processing with Redis broker.
"""

from celery import Celery
from celery.schedules import crontab
from app.config import settings

# Create Celery app
celery_app = Celery(
    "tutorhub",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.tasks.notifications"]
)

# Celery configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,  # 5 minutes max
    task_soft_time_limit=240,  # 4 minutes soft limit
)

# Periodic tasks schedule
celery_app.conf.beat_schedule = {
    "send-lesson-reminders": {
        "task": "app.tasks.notifications.send_lesson_reminders",
        "schedule": crontab(hour=9, minute=0),  # Daily at 9 AM
    },
}

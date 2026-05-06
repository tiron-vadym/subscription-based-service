import logging
from typing import Any

from app.services import analytics
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="tasks.analytics_event_log")
def analytics_event_log_task(event_name: str, **context: Any) -> None:
    analytics.track_event(event_name, **context)
    logger.info("analytics_event=%s context=%s", event_name, context)


def enqueue_analytics_event(event_name: str, **context: Any) -> str | None:
    try:
        result = analytics_event_log_task.delay(event_name, **context)
        return result.id if result else None
    except Exception:
        logger.exception("failed to enqueue analytics event")
        analytics_event_log_task(event_name, **context)
        return None

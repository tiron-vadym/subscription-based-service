from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "subscription_service",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
    task_eager_propagates=True,
    timezone="UTC",
    enable_utc=True,
    task_autoretry_for=(Exception,),
    task_max_retries=3,
    task_default_retry_delay=60,
    task_default_time_limit=600,
    task_soft_time_limit=540,
    broker_connection_retry_on_startup=True,
    broker_connection_retry=True,
    broker_connection_max_retries=10,
    worker_prefetch_multiplier=4,
    worker_max_tasks_per_child=1000,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    result_expires=3600,
)

# Import task modules so Celery registers them.
from app.tasks import analytics_tasks  # noqa: F401
from app.tasks import email_tasks  # noqa: F401

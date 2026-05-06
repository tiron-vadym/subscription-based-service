import logging

from app.services.emailer import send_email_now
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    name="tasks.send_email",
    autoretry_for=(Exception,),
    retry_kwargs={"max_retries": 3},
    retry_backoff=True,
)
def send_email_task(to_email: str, subject: str, body: str) -> None:
    send_email_now(to_email=to_email, subject=subject, body=body)


def enqueue_email(to_email: str, subject: str, body: str) -> str | None:
    logger.info("enqueue_email called: to_email=%s subject=%s", to_email, subject)
    try:
        result = send_email_task.delay(to_email, subject, body)
        task_id = result.id if result else None
        logger.info("Email task enqueued: task_id=%s", task_id)
        return task_id
    except Exception as exc:
        logger.warning("Celery enqueue failed, fallback to sync email send: %s", exc)
        send_email_now(to_email=to_email, subject=subject, body=body)
        return None

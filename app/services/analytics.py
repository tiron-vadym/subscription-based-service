import logging
from typing import Any

logger = logging.getLogger(__name__)


def track_event(event_name: str, **context: Any) -> None:
    logger.info("event=%s context=%s", event_name, context)

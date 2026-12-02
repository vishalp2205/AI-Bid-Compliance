"""
Celery application.

The verification pipeline is long-running (OCR, embedding, LLM calls), so it
belongs on a queue. But a hackathon demo must never die because Redis did not
start: `run_task` below dispatches to the queue when the broker is reachable
and otherwise calls the function directly, in-process. Same code path, same
result, slower -- which is the correct trade-off for a demo.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from celery import Celery

from app.core.config import settings
from app.core.logging import get_logger

log = get_logger(__name__)

celery_app = Celery(
    "codestrix",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=60 * 20,        # hard kill after 20 minutes
    task_soft_time_limit=60 * 18,   # raise inside the task at 18
    worker_max_tasks_per_child=50,  # recycle workers; OCR libraries leak
    task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
)


def broker_is_reachable(timeout_seconds: float = 1.0) -> bool:
    """Cheap Redis ping. Never raises."""
    try:
        import redis

        redis.Redis.from_url(
            settings.CELERY_BROKER_URL, socket_connect_timeout=timeout_seconds
        ).ping()
        return True
    except Exception:  # noqa: BLE001
        return False


def run_task(task, *args: Any, **kwargs: Any) -> tuple[str, Any]:
    """
    Dispatch a Celery task, falling back to synchronous execution.

    Returns (mode, payload) where mode is "queued" (payload is the task id) or
    "inline" (payload is the task's return value).
    """
    if settings.CELERY_TASK_ALWAYS_EAGER or not broker_is_reachable():
        log.warning("celery_fallback_inline", extra={"task": task.name})
        fn: Callable = task.run if hasattr(task, "run") else task
        return "inline", fn(*args, **kwargs)

    async_result = task.delay(*args, **kwargs)
    return "queued", async_result.id

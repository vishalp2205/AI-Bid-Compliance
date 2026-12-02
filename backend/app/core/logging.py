"""
Structured JSON logging.

Every log line is a single JSON object so that a hosting platform (Render,
CloudWatch, Loki) can index it without a custom parser. During local
development set LOG_PRETTY=1 for human-readable output instead.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    """Render a LogRecord as one line of JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Anything attached via logger.info("...", extra={"bid_id": 3}) is
        # merged into the JSON object so logs stay queryable.
        reserved = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {
            "asctime",
            "message",
            "taskName",
        }
        for key, value in record.__dict__.items():
            if key not in reserved and not key.startswith("_"):
                payload[key] = value

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Install the formatter on the root logger. Safe to call more than once."""
    handler = logging.StreamHandler(sys.stdout)

    if os.getenv("LOG_PRETTY") == "1":
        handler.setFormatter(
            logging.Formatter("%(asctime)s  %(levelname)-8s %(name)s  %(message)s")
        )
    else:
        handler.setFormatter(JsonFormatter())

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())

    # Uvicorn installs its own handlers; make them use ours instead.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(name)
        lg.handlers = [handler]
        lg.propagate = False


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)

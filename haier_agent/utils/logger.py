"""Structured JSON logger using the standard logging module."""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Any


class JSONFormatter(logging.Formatter):
    """Format log records as single-line JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }

        # Merge extra keyword arguments passed via logger.info("event", key=val)
        for key, val in record.__dict__.items():
            if key not in logging.LogRecord.__dict__ and key not in (
                "message", "msg", "args", "exc_info", "exc_text",
                "stack_info", "created", "msecs", "relativeCreated",
                "levelno", "funcName", "pathname", "filename",
                "module", "lineno", "name", "levelname", "thread",
                "threadName", "process", "processName", "taskName",
            ):
                log_entry[key] = val

        if record.exc_info and record.exc_info[1]:
            log_entry["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_entry, ensure_ascii=False, default=str)


class StructuredLogger(logging.Logger):
    """Logger subclass that supports keyword arguments for structured fields."""

    # LogRecord reserved attribute names that must not appear in extra
    _RESERVED = frozenset({
        "name", "msg", "args", "created", "relativeCreated", "exc_info",
        "exc_text", "stack_info", "lineno", "funcName", "pathname",
        "filename", "module", "levelno", "levelname", "thread",
        "threadName", "process", "processName", "taskName", "message",
        "msecs",
    })

    def _log(self, level, msg, args, exc_info=None, extra=None, stack_info=False, stacklevel=1, **kwargs):
        if kwargs:
            extra = extra or {}
            for k, v in kwargs.items():
                # Prefix reserved keys to avoid LogRecord collision
                key = f"_{k}" if k in self._RESERVED else k
                extra[key] = v
        super()._log(level, msg, args, exc_info=exc_info, extra=extra, stack_info=stack_info, stacklevel=stacklevel + 1)


# Install our logger class globally
logging.setLoggerClass(StructuredLogger)

_configured = False


def _configure_root():
    global _configured
    if _configured:
        return
    _configured = True

    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(JSONFormatter())

    root = logging.getLogger("haier_agent")
    level = os.environ.get("HAIER_LOG_LEVEL", "INFO").upper()
    root.setLevel(getattr(logging, level, logging.INFO))
    root.addHandler(handler)
    root.propagate = False


def get_logger(name: str) -> StructuredLogger:
    """Return a structured logger scoped under ``haier_agent``."""
    _configure_root()
    return logging.getLogger(f"haier_agent.{name}")  # type: ignore[return-value]

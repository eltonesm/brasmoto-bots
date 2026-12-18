"""Console logging setup and structured events. Never log credentials."""
from __future__ import annotations

import logging
from typing import Any

from brasmoto_bots.shared.observability.execution import current_execution_id

_FORMAT = "%(asctime)s %(levelname)-7s [%(execution_id)s] %(message)s"


class ExecutionIdFilter(logging.Filter):
    """Adds the current execution id to every record (shown as [id] in the console)."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.execution_id = current_execution_id()
        return True


def configure_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(level=level, format=_FORMAT, datefmt="%H:%M:%S")
    for handler in logging.getLogger().handlers:
        if not any(isinstance(f, ExecutionIdFilter) for f in handler.filters):
            handler.addFilter(ExecutionIdFilter())


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


def _format_value(value: Any) -> str:
    text = str(value)
    return repr(text) if (not text or any(c.isspace() for c in text)) else text


def log_event(logger: logging.Logger, level: int, event: str, **fields: Any) -> None:
    """Structured line: `event key=value ...` (easy to grep and to parse later)."""
    pairs = " ".join(f"{key}={_format_value(value)}" for key, value in fields.items())
    message = f"{event} {pairs}" if pairs else event
    logger.log(level, "%s", message)

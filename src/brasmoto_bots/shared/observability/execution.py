"""Identification of each execution (task), propagated to every log line of that execution."""
from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

NO_EXECUTION = "-"
_current: ContextVar[str] = ContextVar("execution_id", default=NO_EXECUTION)


def new_execution_id() -> str:
    return uuid.uuid4().hex[:12]


def current_execution_id() -> str:
    return _current.get()


@contextmanager
def execution_scope(execution_id: str) -> Iterator[str]:
    """Every log record emitted inside this block carries `execution_id`."""
    token = _current.set(execution_id)
    try:
        yield execution_id
    finally:
        _current.reset(token)

"""Exceptions and helpers shared by every bot."""
from __future__ import annotations


class BrasmotoError(Exception):
    """Base of the project's own exceptions: an expected, already explained failure."""


class ConfigError(BrasmotoError):
    """Raised when a required setting is missing or invalid."""


def first_line(exc: BaseException) -> str:
    """First line of an exception message, safe for empty messages."""
    lines = str(exc).splitlines()
    return lines[0] if lines else type(exc).__name__

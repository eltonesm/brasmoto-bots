from __future__ import annotations


class BrasmotoError(Exception):
    ...


class ConfigError(BrasmotoError):
    ...


def first_line(exc: BaseException) -> str:
    lines = str(exc).splitlines()
    return lines[0] if lines else type(exc).__name__

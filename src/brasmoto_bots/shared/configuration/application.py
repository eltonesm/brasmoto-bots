from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from brasmoto_bots.shared.configuration.loader import (
    LoadedConfiguration,
    get_int,
    get_optional_str,
    get_str,
    load_configuration,
)
from brasmoto_bots.shared.exceptions import ConfigError


@dataclass(frozen=True)
class ApiSettings:
    host: str
    port: int
    prefix: str


@dataclass(frozen=True)
class ApplicationSettings:
    name: str
    environment: str
    api: ApiSettings
    log_level: str

    @classmethod
    def from_configuration(cls, loaded: LoadedConfiguration) -> ApplicationSettings:
        tree: dict[str, Any] = loaded.tree
        port = get_int(tree, "api.porta")
        if not 1 <= port <= 65535:
            raise ConfigError(f"api.porta deve estar entre 1 e 65535 (recebido {port})")
        prefix = get_optional_str(tree, "api.prefixo")
        if prefix and (not prefix.startswith("/") or prefix.endswith("/")):
            raise ConfigError(f"api.prefixo deve começar com / e não terminar com / (recebido {prefix!r})")
        level = get_str(tree, "logging.nivel").strip().upper()
        if level not in logging.getLevelNamesMapping():
            raise ConfigError(f"logging.nivel inválido: {level!r}")
        return cls(
            name=get_str(tree, "aplicacao.nome"),
            environment=loaded.environment,
            api=ApiSettings(host=get_str(tree, "api.host"), port=port, prefix=prefix),
            log_level=level,
        )

    @classmethod
    def load(cls) -> ApplicationSettings:
        return cls.from_configuration(load_configuration())

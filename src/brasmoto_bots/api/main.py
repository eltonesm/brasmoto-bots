from __future__ import annotations

import logging
import sys

import uvicorn

from brasmoto_bots.api.aplicacao import criar_aplicacao
from brasmoto_bots.shared.configuration.application import ApplicationSettings
from brasmoto_bots.shared.exceptions import ConfigError
from brasmoto_bots.shared.logging import configure_logging, get_logger

SAIDA_ERRO_DE_CONFIGURACAO = 2

_log = get_logger("api")


def main() -> int:
    configure_logging()
    try:
        configuracoes = ApplicationSettings.load()
    except ConfigError as exc:
        _log.error("[ERRO DE CONFIGURAÇÃO] %s", exc)
        return SAIDA_ERRO_DE_CONFIGURACAO
    logging.getLogger().setLevel(configuracoes.log_level)
    uvicorn.run(criar_aplicacao(configuracoes), host=configuracoes.api.host, port=configuracoes.api.port,
                log_level=configuracoes.log_level.lower())
    return 0


if __name__ == "__main__":
    sys.exit(main())

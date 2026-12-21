from __future__ import annotations

from fastapi import FastAPI

from brasmoto_bots.api.controladores.health_controller import criar_roteador_de_saude
from brasmoto_bots.shared.configuration.application import ApplicationSettings


def criar_aplicacao(configuracoes: ApplicationSettings) -> FastAPI:
    aplicacao = FastAPI(title=configuracoes.name)
    aplicacao.include_router(criar_roteador_de_saude(configuracoes), prefix=configuracoes.api.prefix)
    return aplicacao

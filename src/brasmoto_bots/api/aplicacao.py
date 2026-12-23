from __future__ import annotations

from fastapi import FastAPI

from brasmoto_bots.api.controller.health_controller import criar_roteador_de_saude
from brasmoto_bots.bots.momento_magico.controller.momento_magico_controller import criar_roteador_momento_magico
from brasmoto_bots.bots.momento_magico.interfaces.integracao.executor import ExecutorDeExecucoes
from brasmoto_bots.bots.momento_magico.main import montar_caso_de_uso_momento_magico
from brasmoto_bots.shared.configuration.application import ApplicationSettings


def criar_aplicacao(configuracoes: ApplicationSettings) -> FastAPI:
    aplicacao = FastAPI(title=configuracoes.name)
    aplicacao.include_router(criar_roteador_de_saude(configuracoes), prefix=configuracoes.api.prefix)
    executor = ExecutorDeExecucoes(montar_caso_de_uso_momento_magico)
    aplicacao.include_router(criar_roteador_momento_magico(executor), prefix=configuracoes.api.prefix)
    return aplicacao

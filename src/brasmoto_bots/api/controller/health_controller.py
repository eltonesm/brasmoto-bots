from __future__ import annotations

from fastapi import APIRouter

from brasmoto_bots.api.controller.response.resposta_de_saude import RespostaDeSaude
from brasmoto_bots.shared.configuration.application import ApplicationSettings


def criar_roteador_de_saude(configuracoes: ApplicationSettings) -> APIRouter:
    roteador = APIRouter(tags=["Saúde"])

    @roteador.get("/health", response_model=RespostaDeSaude, summary="Estado da aplicação")
    def verificar_saude() -> RespostaDeSaude:
        return RespostaDeSaude(status="UP", nome=configuracoes.name, ambiente=configuracoes.environment)

    return roteador

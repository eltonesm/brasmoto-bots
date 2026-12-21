from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from brasmoto_bots.shared.configuration.application import ApplicationSettings


class RespostaDeSaude(BaseModel):
    status: str
    nome: str
    ambiente: str


def criar_roteador_de_saude(configuracoes: ApplicationSettings) -> APIRouter:
    roteador = APIRouter(tags=["Saúde"])

    @roteador.get("/health", response_model=RespostaDeSaude, summary="Estado da aplicação")
    def verificar_saude() -> RespostaDeSaude:
        return RespostaDeSaude(status="UP", nome=configuracoes.name, ambiente=configuracoes.environment)

    return roteador

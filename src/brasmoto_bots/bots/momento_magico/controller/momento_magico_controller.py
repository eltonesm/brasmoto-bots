from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Response, status

from brasmoto_bots.bots.momento_magico.interfaces.integracao.executor import (
    ExecucaoEmAndamento,
    ExecutorDeExecucoes,
)
from brasmoto_bots.bots.momento_magico.controller.request.solicitacao_execucao import SolicitacaoExecucao
from brasmoto_bots.shared.exceptions import ConfigError
from brasmoto_bots.shared.logging import get_logger, log_event

_log = get_logger(__name__)


def criar_roteador_momento_magico(executor: ExecutorDeExecucoes) -> APIRouter:
    roteador = APIRouter(prefix="/momento-magico", tags=["Momento Mágico"])

    @roteador.post("/execucoes", status_code=status.HTTP_202_ACCEPTED, response_class=Response,
                   summary="Recebe uma execução do backend e processa em segundo plano")
    def receber_execucao(solicitacao: SolicitacaoExecucao) -> Response:
        try:
            executor.solicitar(solicitacao)
        except ExecucaoEmAndamento as exc:
            raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
        except ConfigError as exc:
            log_event(_log, logging.ERROR, "execucao.configuracao_invalida", mensagem=str(exc))
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                                "Bot sem configuração válida para executar") from exc
        return Response(status_code=status.HTTP_202_ACCEPTED)

    return roteador

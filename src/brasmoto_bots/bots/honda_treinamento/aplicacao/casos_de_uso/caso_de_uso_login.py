from __future__ import annotations

import logging
import time

from brasmoto_bots.bots.honda_treinamento.aplicacao.contratos.saida.portal_de_treinamento import PortalDeTreinamento
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.requisicoes.requisicao_de_login import RequisicaoDeLogin
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_de_login import RespostaDeLogin
from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_do_login import StatusDoLogin
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_do_login import ResultadoDoLogin
from brasmoto_bots.shared.exceptions import first_line
from brasmoto_bots.shared.logging import get_logger, log_event
from brasmoto_bots.shared.observability.execution import execution_scope

_log = get_logger(__name__)

_NIVEL_POR_STATUS = {
    StatusDoLogin.SUCESSO: logging.INFO,
    StatusDoLogin.FALHA: logging.WARNING,
    StatusDoLogin.BLOQUEADO: logging.WARNING,
    StatusDoLogin.ERRO: logging.ERROR,
}


class CasoDeUsoLogin:
    def __init__(self, portal: PortalDeTreinamento) -> None:
        self._portal = portal

    def executar(self, requisicao: RequisicaoDeLogin) -> RespostaDeLogin:
        with execution_scope(requisicao.id_execucao):
            log_event(_log, logging.INFO, "login.iniciado")
            inicio = time.monotonic()
            try:
                resultado = self._portal.realizar_login(requisicao.credenciais)
            except Exception as exc:
                resultado = ResultadoDoLogin(StatusDoLogin.ERRO, f"{type(exc).__name__}: {first_line(exc)}")
            resposta = RespostaDeLogin(
                id_execucao=requisicao.id_execucao,
                status=resultado.status,
                mensagem=resultado.mensagem,
                duracao_ms=int((time.monotonic() - inicio) * 1000),
            )
            log_event(_log, _NIVEL_POR_STATUS[resposta.status], "login.finalizado",
                      status=resposta.status.name, duracao_ms=resposta.duracao_ms,
                      mensagem=resposta.mensagem)
            return resposta

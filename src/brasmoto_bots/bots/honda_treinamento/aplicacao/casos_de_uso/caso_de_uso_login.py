"""Caso de uso CasoDeUsoLogin: entrar no portal de treinamento (implementa RealizarLogin).

Por que existe: o login é um fluxo próprio (comando `login`), útil para conferir as
credenciais sem fazer nenhum curso. Ele mede o tempo, registra o resultado nos logs e garante
que nenhuma falha escape como exceção.

Quem usa: interfaces/cli/comando_login.py, pela porta RealizarLogin. Quem é usado: a porta de
saída PortalDeTreinamento, recebida no construtor (injeção de dependências: veja main.py).

ContextVar e o id da execução nos logs
--------------------------------------
`with execution_scope(id):` (do pacote shared) guarda o id da execução em uma ContextVar
(contextvars.ContextVar). Uma ContextVar é uma variável "global por contexto": cada thread, ou
cada tarefa assíncrona, enxerga o próprio valor. É o equivalente ao ThreadLocal do Java, ou ao
MDC do SLF4J/Logback. Um filtro de log lê esse valor e o coloca em todas as linhas
("INFO [35cd45fa9ef5] login.finalizado ..."), sem precisar passar o id para cada função. Ao sair
do `with`, o valor anterior é restaurado.
"""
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

_log = get_logger(__name__)  # __name__ é o nome do módulo; vira o nome do logger, como no Java

# Nível de log de cada desfecho: bloqueio é aviso (precisa de uma pessoa, não é defeito do bot).
_NIVEL_POR_STATUS = {
    StatusDoLogin.SUCESSO: logging.INFO,
    StatusDoLogin.FALHA: logging.WARNING,
    StatusDoLogin.BLOQUEADO: logging.WARNING,
    StatusDoLogin.ERRO: logging.ERROR,
}


class CasoDeUsoLogin:
    """Executa um login e devolve sempre uma RespostaDeLogin."""

    def __init__(self, portal: PortalDeTreinamento) -> None:
        """Recebe a porta de saída já pronta (injeção pelo construtor, como no Spring).

        Parâmetros:
            portal: implementação do PortalDeTreinamento (PortalAcademia em produção).
        """
        # O sublinhado inicial marca o atributo como interno. Python não tem `private`: é uma
        # convenção respeitada pelas pessoas e pelas ferramentas.
        self._portal = portal

    def executar(self, requisicao: RequisicaoDeLogin) -> RespostaDeLogin:
        """Faz o login e registra o resultado nos logs.

        Nunca lança exceção: uma falha inesperada vira uma resposta ERRO, e uma execução
        seguinte pode continuar normalmente.

        Parâmetros:
            requisicao: credenciais e id da execução.

        Retorna:
            A resposta com status, mensagem e duração.
        """
        with execution_scope(requisicao.id_execucao):
            log_event(_log, logging.INFO, "login.iniciado")
            inicio = time.monotonic()  # relógio que só avança: próprio para medir duração
            try:
                resultado = self._portal.realizar_login(requisicao.credenciais)
            # Capturar Exception (e não BaseException) deixa passar Ctrl+C (KeyboardInterrupt) e
            # o encerramento do programa, que devem interromper a execução.
            except Exception as exc:  # noqa: BLE001 - isola a falha nesta execução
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

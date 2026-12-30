from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import AbstractContextManager
from uuid import UUID

from brasmoto_bots.bots.momento_magico.aplicacao.contratos.entrada.processar_momento_magico import (
    ProcessarMomentoMagico,
)
from brasmoto_bots.bots.momento_magico.aplicacao.dto.requisicoes.requisicao_momento_magico import (
    RequisicaoMomentoMagico,
)
from brasmoto_bots.bots.momento_magico.configuracoes import Configuracoes
from brasmoto_bots.bots.momento_magico.dominio.excecoes import ChassiInvalido
from brasmoto_bots.bots.momento_magico.infraestrutura.integracao.cliente_de_callback import ClienteDeCallback
from brasmoto_bots.bots.momento_magico.controller.response.momento_magico_response import (
    ResultadoExecucao,
    RetornoBot,
    StatusExecucao,
    StatusVeiculo,
)
from brasmoto_bots.bots.momento_magico.interfaces.integracao.traducao import (
    resultado_da_resposta,
    resultado_de_chassis_invalidos,
    resultado_de_falha_geral,
    resultado_de_loja_sem_conta,
)
from brasmoto_bots.bots.momento_magico.interfaces.validacao_do_chassi import validar_chassi
from brasmoto_bots.bots.momento_magico.controller.request.solicitacao_execucao import ChassiSolicitado, SolicitacaoExecucao
from brasmoto_bots.shared.exceptions import ConfigError, first_line
from brasmoto_bots.shared.logging import get_logger, log_event
from brasmoto_bots.shared.observability.execution import current_execution_id, execution_scope

FornecedorDeCasoDeUso = Callable[[Configuracoes], AbstractContextManager[ProcessarMomentoMagico]]

_log = get_logger(__name__)


class ExecucaoEmAndamento(Exception):
    ...


class ExecutorDeExecucoes:
    def __init__(self, fornecer_caso_de_uso: FornecedorDeCasoDeUso,
                 carregar_configuracoes: Callable[[], Configuracoes] = Configuracoes.carregar) -> None:
        self._fornecer_caso_de_uso = fornecer_caso_de_uso
        self._carregar_configuracoes = carregar_configuracoes
        self._trava = threading.Lock()
        self._ativa: UUID | None = None
        self._fila = ThreadPoolExecutor(max_workers=1, thread_name_prefix="momento-magico")

    def solicitar(self, solicitacao: SolicitacaoExecucao) -> None:
        configuracoes = self._carregar_configuracoes()
        if not configuracoes.integracao.url_callback:
            raise ConfigError("integracao.url_callback não configurada")
        execucao_id = solicitacao.execucao_id
        with self._trava:
            if self._ativa is not None:
                raise ExecucaoEmAndamento(f"A execução {self._ativa} ainda está em andamento")
            self._ativa = execucao_id
        self._fila.submit(self._executar, execucao_id, solicitacao, configuracoes)

    def _executar(self, execucao_id: UUID, solicitacao: SolicitacaoExecucao, configuracoes: Configuracoes) -> None:
        with execution_scope(str(execucao_id)):
            try:
                log_event(_log, logging.INFO, "execucao.recebida", veiculo_id=solicitacao.veiculo_id,
                          chassi=solicitacao.chassi, loja=solicitacao.loja)
                resultado = self._processar([solicitacao], solicitacao.loja, configuracoes)
                for v in resultado.veiculos:
                    log_event(_log, logging.INFO, "resultado.obtido", veiculo_id=v.veiculo_id, chassi=v.chassi,
                              resultado=v.status.value, mensagem=v.mensagem)
                url = f"{configuracoes.integracao.url_callback.rstrip('/')}/{execucao_id}/resultado"
                ClienteDeCallback(configuracoes.integracao).enviar(url, _retorno_ao_backend(resultado))
            except Exception as exc:
                log_event(_log, logging.ERROR, "execucao.erro_inesperado", erro=type(exc).__name__,
                          mensagem=first_line(exc))
            finally:
                with self._trava:
                    self._ativa = None
                log_event(_log, logging.INFO, "execucao.finalizada")

    def _processar(self, chassis: list[ChassiSolicitado], loja: str,
                   configuracoes: Configuracoes) -> ResultadoExecucao:
        validos, invalidos = _separar_chassis(chassis)
        if not validos:
            return resultado_de_chassis_invalidos(chassis, invalidos)
        if (conta := configuracoes.conta_da_loja(loja)) is None:
            log_event(_log, logging.ERROR, "loja.sem_conta", loja=loja)
            return resultado_de_loja_sem_conta(chassis, loja)
        requisicao = RequisicaoMomentoMagico(conta, tuple(validos), id_execucao=current_execution_id())
        try:
            with self._fornecer_caso_de_uso(configuracoes) as caso_de_uso:
                log_event(_log, logging.INFO, "navegador.iniciado", headless=configuracoes.headless,
                          canal=configuracoes.canal_navegador)
                resposta = caso_de_uso.executar(requisicao)
        except Exception as exc:
            mensagem = f"Falha ao executar o navegador: {type(exc).__name__}: {first_line(exc)}"
            log_event(_log, logging.ERROR, "navegador.falhou", mensagem=mensagem)
            return resultado_de_falha_geral(chassis, mensagem)
        return resultado_da_resposta(chassis, resposta, invalidos)


def _retorno_ao_backend(resultado: ResultadoExecucao) -> RetornoBot:
    veiculo = resultado.veiculos[0]
    if veiculo.status is StatusVeiculo.CONCLUIDO:
        return RetornoBot(status=StatusExecucao.CONCLUIDO)
    return RetornoBot(status=StatusExecucao.ERRO, mensagem=veiculo.mensagem)


def _separar_chassis(chassis: list[ChassiSolicitado]) -> tuple[list[str], dict[str, str]]:
    validos: list[str] = []
    invalidos: dict[str, str] = {}
    for c in chassis:
        try:
            validos.append(validar_chassi(c.chassi))
        except ChassiInvalido as exc:
            invalidos[c.chassi] = str(exc)
    return validos, invalidos


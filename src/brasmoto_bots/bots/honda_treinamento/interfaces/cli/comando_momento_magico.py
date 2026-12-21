from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager

from brasmoto_bots.bots.honda_treinamento.aplicacao.contratos.entrada.processar_momento_magico import (
    ProcessarMomentoMagico,
)
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.requisicoes.requisicao_momento_magico import (
    RequisicaoMomentoMagico,
)
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_do_chassi import RespostaDoChassi
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_momento_magico import (
    RespostaMomentoMagico,
)
from brasmoto_bots.bots.honda_treinamento.configuracoes import Configuracoes
from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
from brasmoto_bots.bots.honda_treinamento.dominio.excecoes import ChassiInvalido
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.chassi import Chassi
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
from brasmoto_bots.bots.honda_treinamento.interfaces.cli.comando_login import SAIDA_FALHA, SAIDA_SUCESSO
from brasmoto_bots.shared.exceptions import BrasmotoError
from brasmoto_bots.shared.logging import get_logger, log_event
from brasmoto_bots.shared.observability.execution import execution_scope

FornecedorDeMomentoMagico = Callable[[], AbstractContextManager[ProcessarMomentoMagico]]

PROMPT_RESPOSTA_MANUAL = ("Avaliação aberta para o chassi {chassi} (uma única tentativa). Responda "
                          "você mesmo no navegador, clique em 'Finalizar Avaliação' e pressione "
                          "ENTER: o bot verifica a conclusão...")

_log = get_logger("honda_treinamento.cli")


def executar(configuracoes: Configuracoes, chassis: Sequence[str],
             fornecer_caso_de_uso: FornecedorDeMomentoMagico,
             pausar: Callable[[str], object] | None = None,
             escrever: Callable[[str], object] | None = None) -> int:
    pausar = pausar or input
    escrever = escrever or _imprimir
    try:
        valores = tuple(Chassi(c) for c in chassis)
    except ChassiInvalido as exc:
        log_event(_log, logging.ERROR, "bot.entrada_invalida", mensagem=str(exc))
        return SAIDA_FALHA
    requisicao = RequisicaoMomentoMagico(Credenciais(configuracoes.usuario, configuracoes.senha), valores)

    with execution_scope(requisicao.id_execucao):
        log_event(_log, logging.INFO, "bot.iniciando", fluxo="momento_magico",
                  ambiente=configuracoes.ambiente, portal=configuracoes.url_portal,
                  canal=configuracoes.canal_navegador, headless=configuracoes.headless,
                  chassis=",".join(str(c) for c in requisicao.chassis))
        try:
            with fornecer_caso_de_uso() as caso_de_uso:
                vendedor = None if configuracoes.headless else VendedorNoTerminal(pausar)
                resposta = caso_de_uso.executar(requisicao, vendedor=vendedor,
                                                acompanhamento=AcompanhamentoNoTerminal(escrever))
            escrever_resumo(resposta, len(requisicao.chassis), escrever)
        except BrasmotoError as exc:
            log_event(_log, logging.ERROR, "bot.falhou", erro=type(exc).__name__, mensagem=str(exc))
            return SAIDA_FALHA
        return SAIDA_SUCESSO if resposta.sucesso else SAIDA_FALHA


class VendedorNoTerminal:
    def __init__(self, perguntar: Callable[[str], object]) -> None:
        self._perguntar = perguntar

    def responder_manualmente(self, chassi: str) -> None:
        self._perguntar(PROMPT_RESPOSTA_MANUAL.format(chassi=chassi))


def _imprimir(linha: str) -> None:
    print(linha, flush=True)


class AcompanhamentoNoTerminal:
    def __init__(self, escrever: Callable[[str], object]) -> None:
        self._escrever = escrever

    def lote_iniciado(self, total: int) -> None:
        self._escrever("LOTE INICIADO")
        self._escrever(f"Total de chassis: {total}")
        self._escrever("")

    def chassi_finalizado(self, numero: int, item: RespostaDoChassi) -> None:
        self._escrever(f"Chassi {numero} ({item.chassi}): {item.status.name}")
        self._escrever(f"Etapa: {item.etapa.value}")
        self._escrever(f"Mensagem: {item.mensagem}")
        self._escrever("")


def escrever_resumo(resposta: RespostaMomentoMagico, total: int, escrever: Callable[[str], object]) -> None:
    if not resposta.login.sucesso:
        escrever(f"Login: {resposta.login.status.name}")
        escrever(f"Mensagem: {resposta.login.mensagem}")
        escrever("")
    escrever("RESUMO DO LOTE")
    escrever(f"Total: {total}")
    for status in StatusDaEtapa:
        escrever(f"{status.name}: {resposta.contar(status)}")
    escrever(f"NAO_PROCESSADOS: {len(resposta.nao_processados)}"
             + (f" ({', '.join(resposta.nao_processados)})" if resposta.nao_processados else ""))

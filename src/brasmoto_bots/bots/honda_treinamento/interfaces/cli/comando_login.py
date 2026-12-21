from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager

from brasmoto_bots.bots.honda_treinamento.aplicacao.contratos.entrada.realizar_login import RealizarLogin
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.requisicoes.requisicao_de_login import RequisicaoDeLogin
from brasmoto_bots.bots.honda_treinamento.configuracoes import Configuracoes
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
from brasmoto_bots.shared.exceptions import BrasmotoError
from brasmoto_bots.shared.logging import get_logger, log_event
from brasmoto_bots.shared.observability.execution import execution_scope

FornecedorDeLogin = Callable[[], AbstractContextManager[RealizarLogin]]

SAIDA_SUCESSO = 0
SAIDA_FALHA = 1
PROMPT_FECHAR = "Pressione ENTER para fechar o navegador..."

_log = get_logger("honda_treinamento.cli")


def executar(configuracoes: Configuracoes, fornecer_caso_de_uso: FornecedorDeLogin,
             pausar: Callable[[str], object] = input) -> int:
    requisicao = RequisicaoDeLogin(Credenciais(configuracoes.usuario, configuracoes.senha))
    with execution_scope(requisicao.id_execucao):
        log_event(_log, logging.INFO, "bot.iniciando", ambiente=configuracoes.ambiente,
                  portal=configuracoes.url_portal, canal=configuracoes.canal_navegador,
                  headless=configuracoes.headless)
        try:
            with fornecer_caso_de_uso() as caso_de_uso:
                resposta = caso_de_uso.executar(requisicao)
                if not configuracoes.headless:
                    pausar(PROMPT_FECHAR)
        except BrasmotoError as exc:
            log_event(_log, logging.ERROR, "bot.falhou", erro=type(exc).__name__, mensagem=str(exc))
            return SAIDA_FALHA
        return SAIDA_SUCESSO if resposta.sucesso else SAIDA_FALHA

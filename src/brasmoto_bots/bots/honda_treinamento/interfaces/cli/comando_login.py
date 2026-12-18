"""Comando `login`: entra no portal e encerra (uma execução por chamada do programa).

Quem usa: main.py, quando nenhum comando ou o comando `login` é informado. Quem é usado: a porta
de entrada RealizarLogin, entregue por um "fornecedor" que também abre e fecha o navegador.
"""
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

# Função sem parâmetros que devolve um gerenciador de contexto (`with`) com o caso de uso pronto:
# ao entrar, abre o que ele precisa (o navegador); ao sair, fecha. Veja main.py.
FornecedorDeLogin = Callable[[], AbstractContextManager[RealizarLogin]]

SAIDA_SUCESSO = 0
SAIDA_FALHA = 1  # login com falha, bloqueado (CAPTCHA/MFA) ou erro técnico
PROMPT_FECHAR = "Pressione ENTER para fechar o navegador..."

_log = get_logger("honda_treinamento.cli")


def executar(configuracoes: Configuracoes, fornecer_caso_de_uso: FornecedorDeLogin,
             pausar: Callable[[str], object] = input) -> int:
    """Executa o login uma vez e devolve o código de saída do programa.

    Parâmetros:
        configuracoes: credenciais e dados do navegador.
        fornecer_caso_de_uso: abre o navegador e entrega o caso de uso (veja main.py).
        pausar: função que mostra uma mensagem e espera o ENTER; `input` por padrão (os testes
            passam outra função para não esperar o teclado).

    Retorna:
        SAIDA_SUCESSO (0) se o login deu certo; SAIDA_FALHA (1) em qualquer outro caso, inclusive
        falha ao abrir o navegador.
    """
    requisicao = RequisicaoDeLogin(Credenciais(configuracoes.usuario, configuracoes.senha))
    with execution_scope(requisicao.id_execucao):  # ContextVar: veja caso_de_uso_login.py
        log_event(_log, logging.INFO, "bot.iniciando", ambiente=configuracoes.ambiente,
                  portal=configuracoes.url_portal, canal=configuracoes.canal_navegador,
                  headless=configuracoes.headless)
        try:
            with fornecer_caso_de_uso() as caso_de_uso:
                resposta = caso_de_uso.executar(requisicao)
                if not configuracoes.headless:
                    pausar(PROMPT_FECHAR)  # deixa a pessoa ver o resultado na janela
        except BrasmotoError as exc:
            log_event(_log, logging.ERROR, "bot.falhou", erro=type(exc).__name__, mensagem=str(exc))
            return SAIDA_FALHA
        return SAIDA_SUCESSO if resposta.sucesso else SAIDA_FALHA

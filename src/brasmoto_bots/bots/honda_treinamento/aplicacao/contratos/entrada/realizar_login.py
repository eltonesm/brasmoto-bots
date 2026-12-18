"""Porta de entrada RealizarLogin: o que uma interface chama para entrar no portal.

Por que existe: a interface de linha de comando depende deste contrato, não da classe
CasoDeUsoLogin. Assim, uma futura entrada HTTP ou por fila usa o mesmo contrato, e os testes da
linha de comando usam um dublê no lugar do caso de uso. Protocol: veja
aplicacao/contratos/saida/portal_de_treinamento.py.
"""
from __future__ import annotations

from typing import Protocol

from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.requisicoes.requisicao_de_login import RequisicaoDeLogin
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_de_login import RespostaDeLogin


class RealizarLogin(Protocol):
    """Contrato do caso de uso de login (implementado por CasoDeUsoLogin)."""

    def executar(self, requisicao: RequisicaoDeLogin) -> RespostaDeLogin:
        """Faz o login de uma execução.

        Parâmetros:
            requisicao: credenciais e id da execução.

        Retorna:
            A resposta com o status do login. Não deve lançar exceção.
        """
        ...

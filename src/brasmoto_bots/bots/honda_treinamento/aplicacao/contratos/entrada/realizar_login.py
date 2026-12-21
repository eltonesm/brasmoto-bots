from __future__ import annotations

from typing import Protocol

from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.requisicoes.requisicao_de_login import RequisicaoDeLogin
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_de_login import RespostaDeLogin


class RealizarLogin(Protocol):
    def executar(self, requisicao: RequisicaoDeLogin) -> RespostaDeLogin:
        ...

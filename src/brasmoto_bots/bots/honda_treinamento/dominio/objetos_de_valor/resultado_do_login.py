"""Objeto de valor ResultadoDoLogin: o que o portal respondeu à tentativa de login.

Quem usa: o PortalDeTreinamento (porta de saída) devolve este objeto; os casos de uso o
convertem nas suas respostas. Falhas viram um resultado, não uma exceção, para que o fluxo
decida o que fazer sem precisar de try/except em cada chamada.
"""
from __future__ import annotations

from dataclasses import dataclass

from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_do_login import StatusDoLogin


@dataclass(frozen=True)
class ResultadoDoLogin:
    """Resultado de uma tentativa de login.

    Atributos:
        status: classificação do resultado (sucesso, falha, bloqueio ou erro técnico).
        mensagem: explicação para o log, sem credenciais.
    """

    status: StatusDoLogin
    mensagem: str

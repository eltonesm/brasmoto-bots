from __future__ import annotations

from dataclasses import dataclass

from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_do_login import StatusDoLogin


@dataclass(frozen=True)
class ResultadoDoLogin:
    status: StatusDoLogin
    mensagem: str

from __future__ import annotations

from typing import Protocol

from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_do_login import ResultadoDoLogin


class PortalDeTreinamento(Protocol):
    def realizar_login(self, credenciais: Credenciais) -> ResultadoDoLogin:
        ...

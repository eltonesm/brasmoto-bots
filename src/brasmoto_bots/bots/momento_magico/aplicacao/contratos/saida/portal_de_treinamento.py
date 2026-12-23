from __future__ import annotations

from typing import Protocol

from brasmoto_bots.bots.momento_magico.dominio.objetos_de_valor.credenciais import Credenciais
from brasmoto_bots.bots.momento_magico.dominio.objetos_de_valor.resultado_da_etapa import ResultadoDaEtapa


class PortalDeTreinamento(Protocol):
    def realizar_login(self, credenciais: Credenciais) -> ResultadoDaEtapa:
        ...

from __future__ import annotations

from dataclasses import dataclass, field

from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
from brasmoto_bots.shared.observability.execution import new_execution_id


@dataclass(frozen=True)
class RequisicaoDeLogin:
    credenciais: Credenciais
    id_execucao: str = field(default_factory=new_execution_id)

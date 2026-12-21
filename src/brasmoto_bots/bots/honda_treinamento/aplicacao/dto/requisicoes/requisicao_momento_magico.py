from __future__ import annotations

from dataclasses import dataclass, field

from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.chassi import Chassi
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
from brasmoto_bots.shared.observability.execution import new_execution_id


@dataclass(frozen=True)
class RequisicaoMomentoMagico:
    credenciais: Credenciais
    chassis: tuple[Chassi, ...]
    id_execucao: str = field(default_factory=new_execution_id)

    def __post_init__(self) -> None:
        if not self.chassis:
            raise ValueError("Informe ao menos um chassi")
        object.__setattr__(self, "chassis", tuple(dict.fromkeys(self.chassis)))

"""DTO RequisicaoMomentoMagico: um lote de chassis a processar com um único login.

Quem usa: o comando do Momento Mágico cria a requisição; o CasoDeUsoMomentoMagico a executa.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.chassi import Chassi
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
from brasmoto_bots.shared.observability.execution import new_execution_id


@dataclass(frozen=True)
class RequisicaoMomentoMagico:
    """Um lote: um login e, depois, cada chassi na ordem informada.

    Atributos:
        credenciais: usuário e senha do vendedor.
        chassis: chassis do lote, na ordem de processamento (repetidos são descartados).
        id_execucao: identifica esta execução nos logs (gerado se não for informado).

    Exceções:
        ValueError: na criação, se o lote estiver vazio.
    """

    credenciais: Credenciais
    chassis: tuple[Chassi, ...]
    id_execucao: str = field(default_factory=new_execution_id)  # default_factory: veja requisicao_de_login.py

    def __post_init__(self) -> None:
        """Rejeita lote vazio e remove chassis repetidos, mantendo a ordem.

        Exceções:
            ValueError: se nenhum chassi for informado.
        """
        if not self.chassis:
            raise ValueError("Informe ao menos um chassi")
        # dict.fromkeys cria um dicionário com os chassis como chaves: repetidos somem e a ordem
        # de inserção é preservada (como um LinkedHashSet no Java).
        object.__setattr__(self, "chassis", tuple(dict.fromkeys(self.chassis)))

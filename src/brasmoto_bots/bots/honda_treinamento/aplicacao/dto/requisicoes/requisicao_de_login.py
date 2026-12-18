"""DTO RequisicaoDeLogin: os dados de uma execução do caso de uso de login.

Quem usa: o comando de login cria a requisição; o CasoDeUsoLogin a executa.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
from brasmoto_bots.shared.observability.execution import new_execution_id


@dataclass(frozen=True)
class RequisicaoDeLogin:
    """Pedido de login.

    Atributos:
        credenciais: usuário e senha do vendedor.
        id_execucao: identifica esta execução em todas as linhas de log. Se não for informado,
            um novo id é gerado.
    """

    credenciais: Credenciais
    # default_factory chama a função a cada nova instância. Um valor padrão comum
    # (id_execucao: str = new_execution_id()) seria calculado uma única vez, na definição da
    # classe, e todas as requisições teriam o mesmo id.
    id_execucao: str = field(default_factory=new_execution_id)

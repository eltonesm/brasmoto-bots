"""DTO RespostaDeLogin: o resultado de uma execução do caso de uso de login.

Quem usa: o CasoDeUsoLogin cria; o comando de login transforma em código de saída.
"""
from __future__ import annotations

from dataclasses import dataclass

from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_do_login import StatusDoLogin


@dataclass(frozen=True)
class RespostaDeLogin:
    """Resultado do login.

    Atributos:
        id_execucao: o mesmo id da requisição (liga a resposta às linhas de log).
        status: desfecho do login.
        mensagem: explicação, sem credenciais.
        duracao_ms: tempo gasto, em milissegundos.
    """

    id_execucao: str
    status: StatusDoLogin
    mensagem: str
    duracao_ms: int

    @property
    def sucesso(self) -> bool:
        """Se o login foi concluído com sucesso.

        Retorna:
            True quando o status é SUCESSO.
        """
        return self.status is StatusDoLogin.SUCESSO

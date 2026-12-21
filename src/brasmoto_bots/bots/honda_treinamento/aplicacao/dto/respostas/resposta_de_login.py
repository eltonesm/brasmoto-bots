from __future__ import annotations

from dataclasses import dataclass

from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_do_login import StatusDoLogin


@dataclass(frozen=True)
class RespostaDeLogin:
    id_execucao: str
    status: StatusDoLogin
    mensagem: str
    duracao_ms: int

    @property
    def sucesso(self) -> bool:
        return self.status is StatusDoLogin.SUCESSO

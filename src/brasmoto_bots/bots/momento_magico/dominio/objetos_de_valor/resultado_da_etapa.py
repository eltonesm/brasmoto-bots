from __future__ import annotations

from dataclasses import dataclass

from brasmoto_bots.bots.momento_magico.dominio.enumeracoes.status_da_etapa import StatusDaEtapa


@dataclass(frozen=True)
class ResultadoDaEtapa:
    status: StatusDaEtapa
    mensagem: str

    @property
    def sucesso(self) -> bool:
        return self.status is StatusDaEtapa.SUCESSO

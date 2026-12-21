from __future__ import annotations

from dataclasses import dataclass

from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.etapa_momento_magico import EtapaMomentoMagico
from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa


@dataclass(frozen=True)
class RespostaDoChassi:
    chassi: str
    status: StatusDaEtapa
    etapa: EtapaMomentoMagico
    etapas_concluidas: tuple[EtapaMomentoMagico, ...]
    mensagem: str
    duracao_ms: int

    @property
    def representa_falha(self) -> bool:
        return self.status.representa_falha

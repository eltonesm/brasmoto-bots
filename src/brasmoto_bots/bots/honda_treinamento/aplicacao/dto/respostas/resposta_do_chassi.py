"""DTO RespostaDoChassi: o resultado individual de um chassi do lote.

Quem usa: o CasoDeUsoMomentoMagico cria uma por chassi processado; a RespostaMomentoMagico as
reúne. Cada chassi mantém o próprio status, a etapa onde parou e a mensagem do portal.
"""
from __future__ import annotations

from dataclasses import dataclass

from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.etapa_momento_magico import EtapaMomentoMagico
from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa


@dataclass(frozen=True)
class RespostaDoChassi:
    """Resultado de um chassi.

    Atributos:
        chassi: o VIN.
        status: desfecho da última etapa executada (o desfecho do chassi).
        etapa: última etapa executada (onde parou, ou a final).
        etapas_concluidas: etapas que terminaram com SUCESSO, em ordem.
        mensagem: explicação da última etapa.
        duracao_ms: tempo gasto com este chassi, em milissegundos.
    """

    chassi: str
    status: StatusDaEtapa
    etapa: EtapaMomentoMagico
    etapas_concluidas: tuple[EtapaMomentoMagico, ...]
    mensagem: str
    duracao_ms: int

    @property
    def representa_falha(self) -> bool:
        """Se este chassi conta como falha (FALHA, BLOQUEADO ou ERRO).

        Retorna:
            O mesmo que StatusDaEtapa.representa_falha para o status do chassi.
        """
        return self.status.representa_falha

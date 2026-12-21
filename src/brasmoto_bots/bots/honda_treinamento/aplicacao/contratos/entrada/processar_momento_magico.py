from __future__ import annotations

from typing import Protocol

from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.requisicoes.requisicao_momento_magico import (
    RequisicaoMomentoMagico,
)
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_do_chassi import RespostaDoChassi
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_momento_magico import (
    RespostaMomentoMagico,
)


class VendedorPresente(Protocol):
    def responder_manualmente(self, chassi: str) -> None:
        ...


class AcompanhamentoDoLote(Protocol):
    def lote_iniciado(self, total: int) -> None:
        ...

    def chassi_finalizado(self, numero: int, item: RespostaDoChassi) -> None:
        ...


class ProcessarMomentoMagico(Protocol):
    def executar(self, requisicao: RequisicaoMomentoMagico, vendedor: VendedorPresente | None = None,
                 acompanhamento: AcompanhamentoDoLote | None = None) -> RespostaMomentoMagico:
        ...

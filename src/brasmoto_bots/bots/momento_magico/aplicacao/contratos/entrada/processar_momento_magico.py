from __future__ import annotations

from typing import Protocol

from brasmoto_bots.bots.momento_magico.aplicacao.dto.requisicoes.requisicao_momento_magico import (
    RequisicaoMomentoMagico,
)
from brasmoto_bots.bots.momento_magico.aplicacao.dto.respostas.resposta_momento_magico import (
    RespostaMomentoMagico,
)


class ProcessarMomentoMagico(Protocol):
    def executar(self, requisicao: RequisicaoMomentoMagico) -> RespostaMomentoMagico:
        ...

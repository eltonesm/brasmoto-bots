from __future__ import annotations

from enum import Enum


class StatusDaEtapa(Enum):
    SUCESSO = "sucesso"
    JA_CONCLUIDO = "ja_concluido"
    AGUARDANDO_VENDEDOR = "aguardando_vendedor"
    FALHA = "falha"
    BLOQUEADO = "bloqueado"
    ERRO = "erro"

    @property
    def representa_falha(self) -> bool:
        return self in (StatusDaEtapa.FALHA, StatusDaEtapa.BLOQUEADO, StatusDaEtapa.ERRO)

    @property
    def interrompe_o_lote(self) -> bool:
        return self in (StatusDaEtapa.BLOQUEADO, StatusDaEtapa.AGUARDANDO_VENDEDOR)

from __future__ import annotations

from enum import Enum


class StatusDaEtapa(Enum):
    SUCESSO = "sucesso"
    JA_CONCLUIDO = "ja_concluido"
    FALHA = "falha"
    BLOQUEADO = "bloqueado"
    ERRO = "erro"

    @property
    def representa_falha(self) -> bool:
        return self in (StatusDaEtapa.FALHA, StatusDaEtapa.BLOQUEADO, StatusDaEtapa.ERRO)

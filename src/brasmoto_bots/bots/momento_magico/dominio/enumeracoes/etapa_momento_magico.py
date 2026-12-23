from __future__ import annotations

from enum import Enum


class EtapaMomentoMagico(Enum):
    LOGIN = "login"
    MATRICULA = "matricula"
    VIDEO = "video"
    ABERTURA_DA_AVALIACAO = "abertura_da_avaliacao"
    RESPOSTA_DA_AVALIACAO = "resposta_da_avaliacao"
    ENVIO_DA_AVALIACAO = "envio_da_avaliacao"
    VERIFICACAO_DA_CONCLUSAO = "verificacao_da_conclusao"

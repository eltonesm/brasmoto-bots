"""Enumeração EtapaMomentoMagico: as etapas do fluxo, na ordem em que são executadas.

LOGIN acontece uma vez por lote; as demais, uma vez por chassi. Um chassi só termina em SUCESSO
depois de VERIFICACAO_DA_CONCLUSAO, quando o portal mostrou que o treinamento foi concluído.
Abrir, responder ou enviar a avaliação não é conclusão.

Quem usa: o caso de uso registra em qual etapa cada chassi parou; os logs mostram o .value.
"""
from __future__ import annotations

from enum import Enum


class EtapaMomentoMagico(Enum):
    """Etapas do Momento Mágico (Enum: veja status_da_etapa.py)."""

    LOGIN = "login"
    MATRICULA = "matricula"
    VIDEO = "video"
    ABERTURA_DA_AVALIACAO = "abertura_da_avaliacao"
    RESPOSTA_DA_AVALIACAO = "resposta_da_avaliacao"
    ENVIO_DA_AVALIACAO = "envio_da_avaliacao"
    VERIFICACAO_DA_CONCLUSAO = "verificacao_da_conclusao"

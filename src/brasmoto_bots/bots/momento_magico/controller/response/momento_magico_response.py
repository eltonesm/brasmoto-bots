from __future__ import annotations

from enum import Enum
from uuid import UUID

from brasmoto_bots.shared.modelos.modelo_base import ModeloBase


class StatusVeiculo(str, Enum):
    CONCLUIDO = "CONCLUIDO"
    ERRO = "ERRO"


class StatusExecucao(str, Enum):
    CONCLUIDO = "CONCLUIDO"
    ERRO = "ERRO"


class RetornoBot(ModeloBase):
    status: StatusExecucao
    mensagem: str | None = None


class ResultadoVeiculo(ModeloBase):
    veiculo_id: UUID
    chassi: str
    status: StatusVeiculo
    mensagem: str | None = None


class ResultadoExecucao(ModeloBase):
    status: StatusExecucao
    quantidade_processada: int
    quantidade_concluida: int
    quantidade_erro: int
    mensagem: str | None = None
    veiculos: list[ResultadoVeiculo]

from __future__ import annotations

from uuid import UUID

from pydantic import Field

from brasmoto_bots.shared.modelos.modelo_base import ModeloBase


class ChassiSolicitado(ModeloBase):
    veiculo_id: UUID
    chassi: str = Field(min_length=1)


class SolicitacaoExecucao(ModeloBase):
    chassis: list[ChassiSolicitado] = Field(min_length=1)

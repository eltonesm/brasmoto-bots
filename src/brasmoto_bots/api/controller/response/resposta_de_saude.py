from __future__ import annotations

from pydantic import BaseModel


class RespostaDeSaude(BaseModel):
    status: str
    nome: str
    ambiente: str

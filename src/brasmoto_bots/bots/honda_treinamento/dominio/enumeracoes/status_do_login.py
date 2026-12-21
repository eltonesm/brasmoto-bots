from __future__ import annotations

from enum import Enum


class StatusDoLogin(Enum):
    SUCESSO = "sucesso"
    FALHA = "falha"
    BLOQUEADO = "bloqueado"
    ERRO = "erro"

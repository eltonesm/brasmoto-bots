"""Enumeração StatusDoLogin: como terminou uma tentativa de login no portal.

Quem usa: o PortalAcademia classifica o login; o comando de login transforma o status no código
de saída do programa. Enumerações são explicadas em status_da_etapa.py.
"""
from __future__ import annotations

from enum import Enum


class StatusDoLogin(Enum):
    """Desfechos possíveis do login. Só SUCESSO permite seguir para o curso."""

    SUCESSO = "sucesso"
    FALHA = "falha"          # o portal recusou o login, ou o login não foi confirmado
    BLOQUEADO = "bloqueado"  # CAPTCHA/MFA/verificação extra: precisa de uma pessoa, nunca é contornado
    ERRO = "erro"            # falha técnica (timeout, página não encontrada...)

from __future__ import annotations

import re

from brasmoto_bots.bots.momento_magico.dominio.excecoes import ChassiInvalido

_FORMATO_VIN = re.compile(r"[A-HJ-NPR-Z0-9]{17}")


def validar_chassi(valor: str) -> str:
    normalizado = re.sub(r"\s", "", valor or "").upper()
    if not _FORMATO_VIN.fullmatch(normalizado):
        raise ChassiInvalido(
            f"Chassi inválido {valor!r}: esperados 17 caracteres "
            "(dígitos e letras, exceto I, O e Q)")
    return normalizado

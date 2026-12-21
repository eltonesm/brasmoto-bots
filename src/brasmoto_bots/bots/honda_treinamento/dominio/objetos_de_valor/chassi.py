from __future__ import annotations

import re
from dataclasses import dataclass

from brasmoto_bots.bots.honda_treinamento.dominio.excecoes import ChassiInvalido

_FORMATO_VIN = re.compile(r"[A-HJ-NPR-Z0-9]{17}")


@dataclass(frozen=True)
class Chassi:
    valor: str

    def __post_init__(self) -> None:
        normalizado = re.sub(r"\s", "", self.valor or "").upper()
        if not _FORMATO_VIN.fullmatch(normalizado):
            raise ChassiInvalido(
                f"Chassi inválido {self.valor!r}: esperados 17 caracteres "
                "(dígitos e letras, exceto I, O e Q)")
        object.__setattr__(self, "valor", normalizado)

    def __str__(self) -> str:
        return self.valor

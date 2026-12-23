from __future__ import annotations

from brasmoto_bots.shared.exceptions import BrasmotoError


class ErroDeDominio(BrasmotoError):
    ...


class CredenciaisInvalidas(ErroDeDominio):
    ...


class ChassiInvalido(ErroDeDominio):
    ...

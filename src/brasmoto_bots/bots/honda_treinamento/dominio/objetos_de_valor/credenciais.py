from __future__ import annotations

from dataclasses import dataclass, field

from brasmoto_bots.bots.honda_treinamento.dominio.excecoes import CredenciaisInvalidas


@dataclass(frozen=True)
class Credenciais:
    usuario: str = field(repr=False)
    senha: str = field(repr=False)

    def __post_init__(self) -> None:
        if not self.usuario.strip() or not self.senha:
            raise CredenciaisInvalidas("Usuário e senha não podem estar vazios")

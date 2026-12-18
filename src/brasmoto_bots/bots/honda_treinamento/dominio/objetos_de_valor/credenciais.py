"""Objeto de valor Credenciais: usuário (CPF) e senha do vendedor no portal.

Por que existe: agrupa os dois dados sensíveis e garante, por construção, que eles nunca
apareçam em logs ou em mensagens de erro.

Quem usa: a interface de linha de comando cria as Credenciais a partir das Configuracoes; o
caso de uso as repassa ao PortalDeTreinamento, que as digita no formulário de login.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from brasmoto_bots.bots.honda_treinamento.dominio.excecoes import CredenciaisInvalidas


@dataclass(frozen=True)  # dataclass e frozen=True: veja chassi.py
class Credenciais:
    """Usuário e senha de acesso ao portal. Imutáveis e ocultos no repr.

    Atributos:
        usuario: login do portal (CPF do vendedor, dado pessoal).
        senha: senha do portal.

    Exceções:
        CredenciaisInvalidas: na criação, se o usuário ou a senha estiverem vazios.
    """

    # field(repr=False) tira o campo do __repr__ gerado pela dataclass. Assim, um log ou um erro
    # que imprima o objeto mostra apenas "Credenciais()", nunca o CPF ou a senha.
    usuario: str = field(repr=False)
    senha: str = field(repr=False)

    def __post_init__(self) -> None:
        """Rejeita credenciais vazias antes de qualquer tentativa de login.

        Exceções:
            CredenciaisInvalidas: se o usuário estiver em branco ou a senha vazia.
        """
        if not self.usuario.strip() or not self.senha:
            raise CredenciaisInvalidas("Usuário e senha não podem estar vazios")

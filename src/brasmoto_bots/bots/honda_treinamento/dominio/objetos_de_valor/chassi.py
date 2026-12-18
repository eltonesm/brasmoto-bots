"""Objeto de valor Chassi: o número do chassi (VIN) de uma motocicleta entregue pelo vendedor.

Por que existe: o chassi vem digitado por uma pessoa na linha de comando. Validar e normalizar
aqui, uma única vez, garante que nenhuma outra parte do bot receba um número malformado e que o
portal nunca seja acionado com um valor errado.

Quem usa: a interface de linha de comando cria os Chassis (e rejeita o lote inteiro se algum for
inválido); o caso de uso e as páginas do Momento Mágico os recebem já válidos.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from brasmoto_bots.bots.honda_treinamento.dominio.excecoes import ChassiInvalido

# VIN: 17 caracteres, dígitos e letras maiúsculas exceto I, O e Q (para não confundir com 1 e 0).
# re.compile prepara a expressão regular uma vez, no carregamento do módulo (como um
# Pattern.compile guardado em um campo static final no Java).
_FORMATO_VIN = re.compile(r"[A-HJ-NPR-Z0-9]{17}")


# @dataclass é um decorador: uma função que recebe a classe e a devolve modificada. Aqui ele gera
# automaticamente __init__, __repr__ e __eq__ a partir dos campos anotados (como o record do
# Java ou o @Value do Lombok). Decoradores são escritos com @ antes de uma classe ou função,
# lembrando anotações Java, mas são código executado na definição, não metadados.
#
# frozen=True torna a instância imutável: atribuir chassi.valor = "..." lança
# dataclasses.FrozenInstanceError. É o equivalente a todos os campos serem final.
@dataclass(frozen=True)
class Chassi:
    """Número de chassi válido, sem espaços e em letras maiúsculas.

    Atributos:
        valor: o VIN normalizado, por exemplo "9C2JC9610VR080192".

    Exceções:
        ChassiInvalido: na criação, se o texto não tiver o formato de um VIN.
    """

    valor: str

    def __post_init__(self) -> None:
        """Valida e normaliza o valor logo após o __init__ gerado pela dataclass.

        __post_init__ é o gancho que a dataclass chama no fim do construtor; faz o papel da
        validação no construtor compacto de um record Java.

        Exceções:
            ChassiInvalido: se, sem espaços e em maiúsculas, o valor não for um VIN.
        """
        normalizado = re.sub(r"\s", "", self.valor or "").upper()
        if not _FORMATO_VIN.fullmatch(normalizado):
            raise ChassiInvalido(
                f"Chassi inválido {self.valor!r}: esperados 17 caracteres "
                "(dígitos e letras, exceto I, O e Q)")
        # Como a classe é frozen, self.valor = ... lançaria erro. object.__setattr__ contorna a
        # proteção apenas aqui, durante a construção, para guardar o valor já normalizado.
        object.__setattr__(self, "valor", normalizado)

    def __str__(self) -> str:
        """Texto usado em logs e mensagens (equivale ao toString do Java).

        Retorna:
            O VIN normalizado.
        """
        return self.valor

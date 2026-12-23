from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RespostaValidada:
    pergunta: str
    alternativa: str

    def __post_init__(self) -> None:
        if not self.pergunta.strip():
            raise ValueError("A pergunta não pode estar vazia.")
        if not self.alternativa.strip():
            raise ValueError("A alternativa não pode estar vazia.")


@dataclass(frozen=True)
class Gabarito:
    respostas: tuple[RespostaValidada, ...]
    quantidade_de_perguntas: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "respostas", tuple(self.respostas))

        if self.quantidade_de_perguntas <= 0:
            raise ValueError("A quantidade de perguntas deve ser maior que zero.")

        if len(self.respostas) != self.quantidade_de_perguntas:
            raise ValueError(
                "A quantidade de respostas do gabarito deve corresponder "
                "à quantidade de perguntas."
            )

        perguntas = [resposta.pergunta for resposta in self.respostas]
        if len(perguntas) != len(set(perguntas)):
            raise ValueError("O gabarito não pode conter perguntas duplicadas.")

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RespostaValidada:
    pergunta: str
    alternativa: str

    def __post_init__(self) -> None:
        if not self.pergunta.strip() or not self.alternativa.strip():
            raise ValueError("Uma resposta validada precisa do texto da pergunta e da alternativa")


@dataclass(frozen=True)
class Gabarito:
    respostas: tuple[RespostaValidada, ...]
    quantidade_de_perguntas: int

    @property
    def completo(self) -> bool:
        return self.quantidade_de_perguntas > 0 and len(self.respostas) == self.quantidade_de_perguntas

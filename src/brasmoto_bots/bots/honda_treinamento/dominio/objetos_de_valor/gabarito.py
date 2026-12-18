"""Objetos de valor da avaliação: as respostas validadas (Gabarito) que o bot pode marcar.

Por que existe: a avaliação do Momento Mágico é uma declaração pessoal do vendedor
("Confirmo que visualizei todo o conteúdo..."). O bot só pode marcar uma alternativa para uma
pergunta cujo texto foi lido no portal e conferido por uma pessoa. O Gabarito reúne essas
perguntas e diz se todas já foram validadas.

Quem usa: configuracoes.py monta o Gabarito a partir do YAML; o caso de uso do Momento Mágico
decide com `completo` se o bot pode responder; as páginas do Momento Mágico comparam os textos
da tela com as perguntas validadas.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RespostaValidada:
    """Uma pergunta da avaliação, com o texto exato lido no portal, e a alternativa a marcar.

    Atributos:
        pergunta: texto completo da pergunta, como aparece na tela.
        alternativa: texto da alternativa a clicar, por exemplo "SIM".

    Exceções:
        ValueError: na criação, se a pergunta ou a alternativa estiverem vazias.
    """

    pergunta: str
    alternativa: str

    def __post_init__(self) -> None:
        """Impede uma resposta sem pergunta ou sem alternativa (o bot não pode adivinhar).

        Exceções:
            ValueError: se algum dos dois textos estiver em branco.
        """
        if not self.pergunta.strip() or not self.alternativa.strip():
            raise ValueError("Uma resposta validada precisa do texto da pergunta e da alternativa")


@dataclass(frozen=True)
class Gabarito:
    """Conjunto de respostas validadas e a quantidade de perguntas que a avaliação tem.

    Atributos:
        respostas: as perguntas já validadas, cada uma com a sua alternativa.
        quantidade_de_perguntas: quantas perguntas a avaliação tem no portal.
    """

    # tuple[RespostaValidada, ...] é uma tupla (sequência imutável) de qualquer tamanho com
    # elementos desse tipo. Usamos tupla em vez de list porque a dataclass é frozen: uma lista
    # ainda poderia ser alterada por dentro.
    respostas: tuple[RespostaValidada, ...]
    quantidade_de_perguntas: int

    @property
    def completo(self) -> bool:
        """Se todas as perguntas da avaliação já têm resposta validada.

        Enquanto for False, o bot não inicia a tentativa sozinho: o vendedor responde no
        navegador e o bot apenas verifica a conclusão.

        Retorna:
            True quando há uma resposta validada para cada pergunta.
        """
        return self.quantidade_de_perguntas > 0 and len(self.respostas) == self.quantidade_de_perguntas

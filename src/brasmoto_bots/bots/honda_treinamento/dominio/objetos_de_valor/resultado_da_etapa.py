"""Objeto de valor ResultadoDaEtapa: o desfecho de uma etapa do fluxo do Momento Mágico.

Quem usa: cada método da porta CursoMomentoMagico devolve um ResultadoDaEtapa; o caso de uso
olha o status para decidir se continua para a próxima etapa ou para aquele chassi.
"""
from __future__ import annotations

from dataclasses import dataclass

from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa


@dataclass(frozen=True)
class ResultadoDaEtapa:
    """Resultado de uma etapa (matrícula, vídeo, avaliação, verificação da conclusão).

    Atributos:
        status: classificação do desfecho.
        mensagem: explicação para o log (inclui o caminho do print de tela quando houver).
    """

    status: StatusDaEtapa
    mensagem: str

    @property
    def sucesso(self) -> bool:
        """Se a etapa terminou com SUCESSO (só então o fluxo segue para a próxima).

        @property permite ler resultado.sucesso como um atributo, sem parênteses, embora seja
        calculado (veja status_da_etapa.py).

        Retorna:
            True quando o status é SUCESSO.
        """
        return self.status is StatusDaEtapa.SUCESSO

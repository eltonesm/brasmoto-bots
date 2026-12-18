"""DTO RespostaMomentoMagico: o resultado consolidado de um lote.

Quem usa: o CasoDeUsoMomentoMagico cria; o comando do Momento Mágico usa `sucesso` para o código
de saída. Os resultados individuais ficam em `itens`, um por chassi processado.
"""
from __future__ import annotations

from dataclasses import dataclass

from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_do_chassi import RespostaDoChassi
from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_da_etapa import ResultadoDaEtapa


@dataclass(frozen=True)
class RespostaMomentoMagico:
    """Resultado de um lote.

    Atributos:
        id_execucao: o mesmo id da requisição.
        login: resultado do login (ou o motivo de o lote não ter começado).
        itens: um resultado por chassi processado, na ordem do lote.
        nao_processados: chassis que ficaram de fora porque o lote parou (login sem sucesso
            ou bloqueio).
        duracao_ms: tempo total do lote, em milissegundos.
    """

    id_execucao: str
    login: ResultadoDaEtapa
    itens: tuple[RespostaDoChassi, ...]
    nao_processados: tuple[str, ...]
    duracao_ms: int

    def contar(self, status: StatusDaEtapa) -> int:
        """Quantos chassis terminaram com o status informado.

        Parâmetros:
            status: o status a contar.

        Retorna:
            A quantidade de itens com esse status.
        """
        # sum() sobre um gerador de 1s: equivale a stream().filter(...).count() no Java.
        return sum(1 for item in self.itens if item.status is status)

    @property
    def falhas(self) -> int:
        """Quantos chassis contam como falha (FALHA, BLOQUEADO ou ERRO).

        Retorna:
            A quantidade de itens com falha.
        """
        return sum(1 for item in self.itens if item.representa_falha)

    @property
    def sucesso(self) -> bool:
        """Se o lote terminou sem falhas.

        Chassis JA_CONCLUIDO não contam contra o lote.

        Retorna:
            True quando o login teve sucesso, todos os chassis foram processados e nenhum falhou.
        """
        return self.login.sucesso and not self.nao_processados and self.falhas == 0

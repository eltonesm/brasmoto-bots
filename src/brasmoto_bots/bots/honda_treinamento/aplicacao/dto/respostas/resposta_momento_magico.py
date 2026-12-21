from __future__ import annotations

from dataclasses import dataclass

from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_do_chassi import RespostaDoChassi
from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_da_etapa import ResultadoDaEtapa


@dataclass(frozen=True)
class RespostaMomentoMagico:
    id_execucao: str
    login: ResultadoDaEtapa
    itens: tuple[RespostaDoChassi, ...]
    nao_processados: tuple[str, ...]
    duracao_ms: int

    def contar(self, status: StatusDaEtapa) -> int:
        return sum(1 for item in self.itens if item.status is status)

    @property
    def falhas(self) -> int:
        return sum(1 for item in self.itens if item.representa_falha)

    @property
    def sucesso(self) -> bool:
        return self.login.sucesso and not self.nao_processados and self.falhas == 0

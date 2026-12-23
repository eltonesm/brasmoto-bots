from __future__ import annotations

from typing import Protocol

from brasmoto_bots.bots.momento_magico.dominio.objetos_de_valor.resultado_da_etapa import ResultadoDaEtapa


class CursoMomentoMagico(Protocol):
    def voltar_ao_inicio(self) -> None:
        ...

    def matricular(self, chassi: str) -> ResultadoDaEtapa:
        ...

    def assistir_video(self) -> ResultadoDaEtapa:
        ...

    def abrir_avaliacao(self) -> ResultadoDaEtapa:
        ...

    def responder_avaliacao(self) -> ResultadoDaEtapa:
        ...

    def enviar_avaliacao(self) -> ResultadoDaEtapa:
        ...

    def verificar_conclusao(self) -> ResultadoDaEtapa:
        ...

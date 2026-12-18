"""Portas de entrada do Momento Mágico: processar um lote e, se preciso, contar com um vendedor.

ProcessarMomentoMagico é o que a interface chama (implementado por CasoDeUsoMomentoMagico).

VendedorPresente é o caminho inverso, usado só quando o gabarito está incompleto: o caso de uso
precisa que uma pessoa responda a avaliação no navegador, e a interface implementa essa espera (no terminal, VendedorNoTerminal em
interfaces/cli/comando_momento_magico.py). Ficar aqui, na aplicação, mantém a regra de
dependência: o caso de uso conhece só o contrato, nunca o terminal.

AcompanhamentoDoLote também vai da aplicação para a interface: o caso de uso avisa o início do
lote e o resultado de cada chassi assim que ele termina, e a interface decide como mostrar (no
terminal, AcompanhamentoNoTerminal). É como um listener/observer do Java.
"""
from __future__ import annotations

from typing import Protocol

from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.requisicoes.requisicao_momento_magico import (
    RequisicaoMomentoMagico,
)
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_do_chassi import RespostaDoChassi
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_momento_magico import (
    RespostaMomentoMagico,
)


class VendedorPresente(Protocol):
    """O vendedor diante do navegador visível, para responder quando o gabarito está incompleto.

    Com o gabarito completo, o caso de uso responde sozinho e não usa este contrato.
    """

    def responder_manualmente(self, chassi: str) -> None:
        """Espera o vendedor responder e enviar a avaliação no navegador.

        Parâmetros:
            chassi: o chassi cuja avaliação está aberta.
        """
        ...


class AcompanhamentoDoLote(Protocol):
    """Quem acompanha o lote enquanto ele é processado (por exemplo, o terminal)."""

    def lote_iniciado(self, total: int) -> None:
        """Avisa que o lote começou.

        Parâmetros:
            total: quantidade de chassis do lote.
        """
        ...

    def chassi_finalizado(self, numero: int, item: RespostaDoChassi) -> None:
        """Avisa o resultado de um chassi logo que ele termina, antes do próximo começar.

        Parâmetros:
            numero: posição do chassi no lote, a partir de 1.
            item: o resultado individual do chassi.
        """
        ...


class ProcessarMomentoMagico(Protocol):
    """Contrato do caso de uso do Momento Mágico (implementado por CasoDeUsoMomentoMagico)."""

    def executar(self, requisicao: RequisicaoMomentoMagico, vendedor: VendedorPresente | None = None,
                 acompanhamento: AcompanhamentoDoLote | None = None) -> RespostaMomentoMagico:
        """Processa o lote de chassis, um por vez, na mesma sessão autenticada.

        Parâmetros:
            requisicao: credenciais e chassis do lote.
            vendedor: quem responde a avaliação se o gabarito estiver incompleto. Com o gabarito
                completo não é usado; incompleto e sem vendedor (None), nada é iniciado e o lote
                termina BLOQUEADO.
            acompanhamento: recebe o início do lote e cada resultado assim que sai (opcional).

        Retorna:
            O resultado consolidado, com um item por chassi processado. Não deve lançar exceção.
        """
        ...

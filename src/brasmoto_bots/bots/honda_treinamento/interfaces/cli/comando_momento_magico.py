"""Comando `momento-magico`: processa um lote de chassis (uma execução por chamada do programa).

Responsabilidades:
  - validar todos os chassis antes de abrir o navegador (um inválido rejeita o lote inteiro);
  - oferecer o vendedor no terminal (VendedorNoTerminal), usado somente se o gabarito estiver
    incompleto; com o gabarito completo, nada é perguntado durante a execução;
  - mostrar no terminal o resultado de cada chassi assim que ele termina e o resumo do lote
    (AcompanhamentoNoTerminal e escrever_resumo);
  - transformar a resposta do lote em código de saída.

Nada é gravado: o terminal é a única saída dos resultados nesta etapa (além dos logs).

Quem usa: main.py. Quem é usado: a porta de entrada ProcessarMomentoMagico.
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager

from brasmoto_bots.bots.honda_treinamento.aplicacao.contratos.entrada.processar_momento_magico import (
    ProcessarMomentoMagico,
)
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.requisicoes.requisicao_momento_magico import (
    RequisicaoMomentoMagico,
)
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_do_chassi import RespostaDoChassi
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_momento_magico import (
    RespostaMomentoMagico,
)
from brasmoto_bots.bots.honda_treinamento.configuracoes import Configuracoes
from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
from brasmoto_bots.bots.honda_treinamento.dominio.excecoes import ChassiInvalido
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.chassi import Chassi
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
from brasmoto_bots.bots.honda_treinamento.interfaces.cli.comando_login import SAIDA_FALHA, SAIDA_SUCESSO
from brasmoto_bots.shared.exceptions import BrasmotoError
from brasmoto_bots.shared.logging import get_logger, log_event
from brasmoto_bots.shared.observability.execution import execution_scope

# Fornecedor do caso de uso dentro de um `with` (abre e fecha o navegador): veja comando_login.py.
FornecedorDeMomentoMagico = Callable[[], AbstractContextManager[ProcessarMomentoMagico]]

PROMPT_RESPOSTA_MANUAL = ("Avaliação aberta para o chassi {chassi} (uma única tentativa). Responda "
                          "você mesmo no navegador, clique em 'Finalizar Avaliação' e pressione "
                          "ENTER: o bot verifica a conclusão...")

_log = get_logger("honda_treinamento.cli")


def executar(configuracoes: Configuracoes, chassis: Sequence[str],
             fornecer_caso_de_uso: FornecedorDeMomentoMagico,
             pausar: Callable[[str], object] | None = None,
             escrever: Callable[[str], object] | None = None) -> int:
    """Valida os chassis, processa o lote e devolve o código de saída do programa.

    SUCESSO de um chassi quer dizer que o portal confirmou a conclusão do treinamento. Com o
    gabarito completo, o fluxo é automático do início ao fim (nenhuma digitação no terminal) e o
    navegador fecha ao terminar. Com o gabarito incompleto, só um vendedor diante do navegador
    visível pode responder; no modo headless, então, nada é iniciado (BLOQUEADO, saída 1).

    Parâmetros:
        configuracoes: credenciais, navegador e textos do curso.
        chassis: os chassis digitados na linha de comando, na ordem de processamento.
        fornecer_caso_de_uso: abre o navegador e entrega o caso de uso (veja main.py).
        pausar: espera o vendedor no terminal (só com gabarito incompleto); None usa `input`
            (resolvido na chamada, para que os testes possam substituí-lo).
        escrever: mostra uma linha de resultado no terminal; None usa `print`.

    Retorna:
        SAIDA_SUCESSO (0) quando nenhum chassi falhou (JA_CONCLUIDO não é falha); SAIDA_FALHA
        (1) em qualquer outro caso, inclusive chassi inválido ou falha ao abrir o navegador.
    """
    pausar = pausar or input
    escrever = escrever or _imprimir
    try:  # a lista inteira é validada antes de abrir o navegador
        valores = tuple(Chassi(c) for c in chassis)
    except ChassiInvalido as exc:
        log_event(_log, logging.ERROR, "bot.entrada_invalida", mensagem=str(exc))
        return SAIDA_FALHA
    requisicao = RequisicaoMomentoMagico(Credenciais(configuracoes.usuario, configuracoes.senha), valores)

    with execution_scope(requisicao.id_execucao):  # ContextVar: veja caso_de_uso_login.py
        log_event(_log, logging.INFO, "bot.iniciando", fluxo="momento_magico",
                  ambiente=configuracoes.ambiente, portal=configuracoes.url_portal,
                  canal=configuracoes.canal_navegador, headless=configuracoes.headless,
                  chassis=",".join(str(c) for c in requisicao.chassis))
        try:
            with fornecer_caso_de_uso() as caso_de_uso:
                vendedor = None if configuracoes.headless else VendedorNoTerminal(pausar)
                resposta = caso_de_uso.executar(requisicao, vendedor=vendedor,
                                                acompanhamento=AcompanhamentoNoTerminal(escrever))
            # fora do `with`: o navegador já foi fechado quando o resumo aparece
            escrever_resumo(resposta, len(requisicao.chassis), escrever)
        except BrasmotoError as exc:
            log_event(_log, logging.ERROR, "bot.falhou", erro=type(exc).__name__, mensagem=str(exc))
            return SAIDA_FALHA
        return SAIDA_SUCESSO if resposta.sucesso else SAIDA_FALHA


class VendedorNoTerminal:
    """Implementa VendedorPresente: o vendedor responde no navegador visível e avisa no terminal.

    Usado somente quando o gabarito está incompleto.

    Não declara que implementa o contrato: basta ter os mesmos métodos (Protocol, veja
    aplicacao/contratos/saida/portal_de_treinamento.py).
    """

    def __init__(self, perguntar: Callable[[str], object]) -> None:
        """Recebe a função que mostra uma pergunta e lê a resposta.

        Parâmetros:
            perguntar: `input` em execução; uma função falsa nos testes.
        """
        self._perguntar = perguntar

    def responder_manualmente(self, chassi: str) -> None:
        """Espera o vendedor responder e enviar a avaliação no navegador e pressionar ENTER.

        Parâmetros:
            chassi: o chassi cuja avaliação está aberta.
        """
        self._perguntar(PROMPT_RESPOSTA_MANUAL.format(chassi=chassi))


def _imprimir(linha: str) -> None:
    """Escreve a linha na saída padrão imediatamente (sem esperar o buffer)."""
    print(linha, flush=True)


class AcompanhamentoNoTerminal:
    """Implementa AcompanhamentoDoLote: escreve o início do lote e cada resultado assim que sai."""

    def __init__(self, escrever: Callable[[str], object]) -> None:
        """Recebe a função que escreve uma linha.

        Parâmetros:
            escrever: `print` em execução; uma função que acumula as linhas nos testes.
        """
        self._escrever = escrever

    def lote_iniciado(self, total: int) -> None:
        """Escreve o cabeçalho do lote.

        Parâmetros:
            total: quantidade de chassis do lote.
        """
        self._escrever("LOTE INICIADO")
        self._escrever(f"Total de chassis: {total}")
        self._escrever("")

    def chassi_finalizado(self, numero: int, item: RespostaDoChassi) -> None:
        """Escreve o resultado de um chassi.

        Parâmetros:
            numero: posição do chassi no lote, a partir de 1.
            item: o resultado do chassi.
        """
        self._escrever(f"Chassi {numero} ({item.chassi}): {item.status.name}")
        self._escrever(f"Etapa: {item.etapa.value}")
        self._escrever(f"Mensagem: {item.mensagem}")
        self._escrever("")


def escrever_resumo(resposta: RespostaMomentoMagico, total: int, escrever: Callable[[str], object]) -> None:
    """Escreve o resumo do lote: login (se não deu certo), contagem por status e não processados.

    Parâmetros:
        resposta: o resultado consolidado do lote.
        total: quantidade de chassis pedidos.
        escrever: função que escreve uma linha.
    """
    if not resposta.login.sucesso:
        escrever(f"Login: {resposta.login.status.name}")
        escrever(f"Mensagem: {resposta.login.mensagem}")
        escrever("")
    escrever("RESUMO DO LOTE")
    escrever(f"Total: {total}")
    for status in StatusDaEtapa:  # na ordem da enumeração: SUCESSO, JA_CONCLUIDO, FALHA, BLOQUEADO, ERRO
        escrever(f"{status.name}: {resposta.contar(status)}")
    escrever(f"NAO_PROCESSADOS: {len(resposta.nao_processados)}"
             + (f" ({', '.join(resposta.nao_processados)})" if resposta.nao_processados else ""))

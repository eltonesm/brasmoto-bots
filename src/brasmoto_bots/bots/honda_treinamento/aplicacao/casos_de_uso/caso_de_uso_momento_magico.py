"""Caso de uso CasoDeUsoMomentoMagico: processar um lote de chassis (implementa ProcessarMomentoMagico).

Fluxo
-----
Um login (PortalDeTreinamento.realizar_login) e, para cada chassi, na ordem:

    matrícula -> vídeo -> abertura da avaliação -> resposta -> envio -> verificação da conclusão

O chassi para na primeira etapa que não terminar em SUCESSO. Desfecho de cada chassi:

    SUCESSO       o portal confirmou a conclusão do treinamento (VERIFICACAO_DA_CONCLUSAO)
    JA_CONCLUIDO  o portal mostra o chassi cadastrado E concluído: nada é repetido, o lote segue
                  e não conta como falha
    FALHA / ERRO  registrado e contado como falha; o lote segue para o próximo chassi
    BLOQUEADO     precisa de uma pessoa (CAPTCHA/MFA, pergunta fora do gabarito, gabarito
                  incompleto sem ninguém para responder): o lote para e o restante fica como
                  não processado

Login sem sucesso para o lote antes do primeiro chassi. Uma FALHA ou um ERRO num chassi não
impede os seguintes; BLOQUEADO (CAPTCHA/MFA, Access Denied, sessão perdida, estado que não pode ser
identificado com segurança) interrompe o lote, porque seguir acionando o portal seria arriscado.

O resultado de cada chassi é entregue ao AcompanhamentoDoLote (se houver) assim que ele termina,
antes do próximo começar; a resposta final traz todos os resultados e os não processados.

Quem responde a avaliação
-------------------------
Com o gabarito completo (todas as perguntas validadas), o bot responde sozinho, sem pedir nada a
ninguém durante a execução, usando somente as respostas do gabarito; uma pergunta diferente na
tela para o chassi em BLOQUEADO sem enviar nada. Com o gabarito incompleto, o bot nunca inicia a
tentativa por conta própria: um vendedor presente responde no navegador; sem vendedor, nada é
iniciado (BLOQUEADO). Em todos os casos, o chassi só é SUCESSO se o portal mostrar a conclusão.

Quem usa: interfaces/cli/comando_momento_magico.py. Quem é usado: as portas PortalDeTreinamento
e CursoMomentoMagico, recebidas no construtor (veja main.py). O id da execução nos logs usa uma
ContextVar (veja caso_de_uso_login.py).
"""
from __future__ import annotations

import logging
import time
from collections.abc import Callable

from brasmoto_bots.bots.honda_treinamento.aplicacao.contratos.entrada.processar_momento_magico import (
    AcompanhamentoDoLote,
    VendedorPresente,
)
from brasmoto_bots.bots.honda_treinamento.aplicacao.contratos.saida.curso_momento_magico import CursoMomentoMagico
from brasmoto_bots.bots.honda_treinamento.aplicacao.contratos.saida.portal_de_treinamento import PortalDeTreinamento
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.requisicoes.requisicao_momento_magico import (
    RequisicaoMomentoMagico,
)
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_do_chassi import RespostaDoChassi
from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_momento_magico import RespostaMomentoMagico
from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.etapa_momento_magico import EtapaMomentoMagico
from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.chassi import Chassi
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.gabarito import Gabarito
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_da_etapa import ResultadoDaEtapa
from brasmoto_bots.shared.exceptions import first_line
from brasmoto_bots.shared.logging import get_logger, log_event
from brasmoto_bots.shared.observability.execution import execution_scope

_log = get_logger(__name__)

_NIVEL_POR_STATUS = {
    StatusDaEtapa.SUCESSO: logging.INFO,
    StatusDaEtapa.JA_CONCLUIDO: logging.INFO,  # resultado de negócio esperado, não é falha
    StatusDaEtapa.FALHA: logging.WARNING,
    StatusDaEtapa.BLOQUEADO: logging.WARNING,  # precisa de uma pessoa
    StatusDaEtapa.ERRO: logging.ERROR,
}

SEM_VENDEDOR = ("Não iniciado: o gabarito está incompleto (há perguntas não validadas), então a "
                "avaliação só pode ser respondida por um vendedor diante do navegador visível, e "
                "nenhum está presente nesta execução. Nada foi matriculado.")

# Apelido de tipo: uma etapa é uma função sem parâmetros que devolve um ResultadoDaEtapa.
# Callable[[], X] equivale a um Supplier<X> do Java.
Etapa = Callable[[], ResultadoDaEtapa]


class CasoDeUsoMomentoMagico:
    """Processa um lote de chassis e devolve sempre uma RespostaMomentoMagico."""

    def __init__(self, portal: PortalDeTreinamento, curso: CursoMomentoMagico,
                 gabarito: Gabarito) -> None:
        """Recebe as portas de saída e o gabarito já prontos (injeção pelo construtor).

        Parâmetros:
            portal: faz o login (PortalAcademia em produção).
            curso: as páginas do Momento Mágico (PaginasMomentoMagico em produção).
            gabarito: respostas validadas da avaliação, vindas da configuração.
        """
        self._portal = portal
        self._curso = curso
        self._gabarito = gabarito

    def _etapas_do_chassi(self, chassi: Chassi,
                          vendedor: VendedorPresente | None) -> tuple[tuple[EtapaMomentoMagico, Etapa], ...]:
        """Monta a sequência de etapas de um chassi, cada uma com a função que a executa.

        Funções internas (closures)
        ---------------------------
        responder() e enviar() são definidas dentro deste método e "capturam" as variáveis ao
        redor (chassi, vendedor, respondida_pelo_vendedor), como uma lambda do Java que usa
        variáveis locais. A lista respondida_pelo_vendedor é a forma de responder() avisar
        enviar() quem respondeu: as duas enxergam a mesma lista. `lambda: ...` cria uma função
        anônima de uma expressão, como `() -> ...` no Java.

        Parâmetros:
            chassi: o chassi em processamento.
            vendedor: quem responde a avaliação quando o gabarito está incompleto (None: ninguém).

        Retorna:
            Pares (etapa, função), na ordem de execução.
        """
        respondida_pelo_vendedor: list[bool] = []

        def responder() -> ResultadoDaEtapa:
            """Responde pelo gabarito completo ou, se ele estiver incompleto, entrega ao vendedor."""
            if self._gabarito.completo:
                respondida_pelo_vendedor.append(False)
                return self._curso.responder_avaliacao(self._gabarito)
            if vendedor is None:  # defesa: executar() já impede o lote nessa situação
                return ResultadoDaEtapa(StatusDaEtapa.BLOQUEADO, SEM_VENDEDOR)
            respondida_pelo_vendedor.append(True)
            vendedor.responder_manualmente(str(chassi))
            return ResultadoDaEtapa(StatusDaEtapa.SUCESSO, "Respondida pelo vendedor no navegador.")

        def enviar() -> ResultadoDaEtapa:
            """Envia a avaliação, a menos que o vendedor já tenha enviado no navegador."""
            if respondida_pelo_vendedor[0]:
                return ResultadoDaEtapa(StatusDaEtapa.SUCESSO, "Enviada pelo vendedor no navegador.")
            return self._curso.enviar_avaliacao()

        return (
            (EtapaMomentoMagico.MATRICULA, lambda: self._curso.matricular(chassi)),
            (EtapaMomentoMagico.VIDEO, self._curso.assistir_video),
            (EtapaMomentoMagico.ABERTURA_DA_AVALIACAO, self._curso.abrir_avaliacao),
            (EtapaMomentoMagico.RESPOSTA_DA_AVALIACAO, responder),
            (EtapaMomentoMagico.ENVIO_DA_AVALIACAO, enviar),
            (EtapaMomentoMagico.VERIFICACAO_DA_CONCLUSAO, self._curso.verificar_conclusao),
        )

    def executar(self, requisicao: RequisicaoMomentoMagico, vendedor: VendedorPresente | None = None,
                 acompanhamento: AcompanhamentoDoLote | None = None) -> RespostaMomentoMagico:
        """Processa o lote: login uma vez e cada chassi em sequência.

        Nunca lança exceção: toda falha vira parte da resposta.

        Parâmetros:
            requisicao: credenciais e chassis do lote.
            vendedor: quem responde a avaliação se o gabarito estiver incompleto; com o gabarito
                completo não é usado. None com o gabarito incompleto impede o início do lote.
            acompanhamento: recebe o início do lote e cada resultado assim que sai (opcional).

        Retorna:
            O resultado consolidado, com o resultado individual de cada chassi.
        """
        with execution_scope(requisicao.id_execucao):
            log_event(_log, logging.INFO, "lote.iniciado", total=len(requisicao.chassis),
                      gabarito_completo=self._gabarito.completo)
            _avisar(acompanhamento, "lote_iniciado", len(requisicao.chassis))
            inicio = time.monotonic()
            itens: list[RespostaDoChassi] = []
            pendentes = list(requisicao.chassis)

            if vendedor is None and not self._gabarito.completo:
                login = ResultadoDaEtapa(StatusDaEtapa.BLOQUEADO, SEM_VENDEDOR)
                log_event(_log, logging.WARNING, "lote.nao_iniciado", mensagem=SEM_VENDEDOR)
            else:
                login = _executar_etapa(EtapaMomentoMagico.LOGIN, lambda: self._realizar_login(requisicao))
            if login.sucesso:
                while pendentes:
                    chassi = pendentes.pop(0)
                    item = self._processar_chassi(chassi, vendedor, primeiro=not itens)
                    itens.append(item)
                    _avisar(acompanhamento, "chassi_finalizado", len(itens), item)
                    if item.status is StatusDaEtapa.BLOQUEADO:
                        break  # precisa de uma pessoa: não continuar acionando o portal

            resposta = RespostaMomentoMagico(
                id_execucao=requisicao.id_execucao,
                login=login,
                itens=tuple(itens),
                nao_processados=tuple(str(c) for c in pendentes),
                duracao_ms=int((time.monotonic() - inicio) * 1000),
            )
            log_event(_log, logging.INFO if resposta.sucesso else logging.WARNING,
                      "lote.finalizado", login=login.status.name, total=len(requisicao.chassis),
                      concluidos=resposta.contar(StatusDaEtapa.SUCESSO),
                      ja_concluidos=resposta.contar(StatusDaEtapa.JA_CONCLUIDO),
                      falhas=resposta.falhas, nao_processados=len(resposta.nao_processados),
                      duracao_ms=resposta.duracao_ms)
            return resposta

    def _realizar_login(self, requisicao: RequisicaoMomentoMagico) -> ResultadoDaEtapa:
        """Faz o login e converte o ResultadoDoLogin em ResultadoDaEtapa.

        Parâmetros:
            requisicao: traz as credenciais.

        Retorna:
            O resultado do login com o status equivalente (os nomes dos membros coincidem).
        """
        resultado = self._portal.realizar_login(requisicao.credenciais)
        # StatusDaEtapa["SUCESSO"] busca o membro pelo nome (como Enum.valueOf no Java).
        return ResultadoDaEtapa(StatusDaEtapa[resultado.status.name], resultado.mensagem)

    def _processar_chassi(self, chassi: Chassi, vendedor: VendedorPresente | None,
                          primeiro: bool) -> RespostaDoChassi:
        """Executa as etapas de um chassi até a primeira que não terminar em SUCESSO.

        Parâmetros:
            chassi: o chassi a processar.
            vendedor: quem responde a avaliação se o gabarito estiver incompleto.
            primeiro: se é o primeiro chassi do lote (os seguintes voltam antes à página inicial).

        Retorna:
            O resultado individual do chassi.
        """
        log_event(_log, logging.INFO, "chassi.iniciado", chassi=str(chassi))
        inicio = time.monotonic()
        concluidas: list[EtapaMomentoMagico] = []
        resultado: ResultadoDaEtapa | None = None
        etapa = EtapaMomentoMagico.MATRICULA
        if not primeiro:
            try:
                self._curso.voltar_ao_inicio()
            except Exception as exc:  # noqa: BLE001 - sem a página inicial, seguir não é seguro
                # BLOQUEADO (e não ERRO): sem voltar ao início, o estado do portal é desconhecido e
                # continuar poderia agir sobre a página errada; o lote é interrompido.
                resultado = ResultadoDaEtapa(StatusDaEtapa.BLOQUEADO, f"Não foi possível voltar à página inicial "
                                                                      f"com segurança ({type(exc).__name__}: "
                                                                      f"{first_line(exc)}); o lote foi interrompido.")
        if resultado is None:
            for etapa, executar in self._etapas_do_chassi(chassi, vendedor):
                resultado = _executar_etapa(etapa, executar, chassi)
                if not resultado.sucesso:
                    break
                concluidas.append(etapa)
        # Garantia da regra "SUCESSO só depois da verificação da conclusão", caso a lista de
        # etapas seja alterada no futuro sem terminar nela.
        if resultado.sucesso and etapa is not EtapaMomentoMagico.VERIFICACAO_DA_CONCLUSAO:  # pragma: no cover
            resultado = ResultadoDaEtapa(StatusDaEtapa.ERRO, "O fluxo terminou antes da verificação da conclusão.")
        item = RespostaDoChassi(
            chassi=str(chassi), status=resultado.status, etapa=etapa, etapas_concluidas=tuple(concluidas),
            mensagem=resultado.mensagem, duracao_ms=int((time.monotonic() - inicio) * 1000))
        log_event(_log, _NIVEL_POR_STATUS[item.status], "chassi.finalizado", chassi=item.chassi,
                  status=item.status.name, etapa=item.etapa.value, duracao_ms=item.duracao_ms,
                  mensagem=item.mensagem)
        return item


def _avisar(acompanhamento: AcompanhamentoDoLote | None, evento: str, *argumentos: object) -> None:
    """Chama o acompanhamento, se houver; uma falha dele é registrada e não interrompe o lote.

    Parâmetros:
        acompanhamento: quem acompanha o lote, ou None.
        evento: nome do método a chamar ("lote_iniciado" ou "chassi_finalizado").
        argumentos: os argumentos do método.
    """
    if acompanhamento is None:
        return
    try:
        getattr(acompanhamento, evento)(*argumentos)  # getattr busca o método pelo nome (reflexão)
    except Exception as exc:  # noqa: BLE001 - mostrar o resultado não pode derrubar o lote
        log_event(_log, logging.WARNING, "lote.acompanhamento_falhou", evento=evento,
                  erro=type(exc).__name__, mensagem=first_line(exc))


def _executar_etapa(etapa: EtapaMomentoMagico, executar: Etapa, chassi: Chassi | None = None) -> ResultadoDaEtapa:
    """Executa uma etapa, mede a duração e registra o resultado; nunca lança exceção.

    Parâmetros:
        etapa: qual etapa está sendo executada (para o log).
        executar: a função que executa a etapa.
        chassi: o chassi em processamento, se houver (o login não tem).

    Retorna:
        O resultado da etapa; uma exceção inesperada vira ERRO.
    """
    # `a | b` entre dicionários cria um novo dicionário com as chaves dos dois.
    campos = {"etapa": etapa.value} | ({"chassi": str(chassi)} if chassi else {})
    log_event(_log, logging.DEBUG, "etapa.iniciada", **campos)  # **campos espalha o dicionário como argumentos nomeados
    inicio = time.monotonic()
    try:
        resultado = executar()
    except Exception as exc:  # noqa: BLE001 - isola a falha neste chassi
        resultado = ResultadoDaEtapa(StatusDaEtapa.ERRO, f"{type(exc).__name__}: {first_line(exc)}")
    log_event(_log, _NIVEL_POR_STATUS[resultado.status], "etapa.finalizada", **campos,
              status=resultado.status.name, duracao_ms=int((time.monotonic() - inicio) * 1000),
              mensagem=resultado.mensagem)
    return resultado

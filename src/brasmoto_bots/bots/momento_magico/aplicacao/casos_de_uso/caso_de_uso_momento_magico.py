from __future__ import annotations

import logging
import time
from collections.abc import Callable

from brasmoto_bots.bots.momento_magico.aplicacao.contratos.saida.curso_momento_magico import CursoMomentoMagico
from brasmoto_bots.bots.momento_magico.aplicacao.contratos.saida.portal_de_treinamento import PortalDeTreinamento
from brasmoto_bots.bots.momento_magico.aplicacao.dto.requisicoes.requisicao_momento_magico import (
    RequisicaoMomentoMagico,
)
from brasmoto_bots.bots.momento_magico.aplicacao.dto.respostas.resposta_do_chassi import RespostaDoChassi
from brasmoto_bots.bots.momento_magico.aplicacao.dto.respostas.resposta_momento_magico import RespostaMomentoMagico
from brasmoto_bots.bots.momento_magico.dominio.enumeracoes.etapa_momento_magico import EtapaMomentoMagico
from brasmoto_bots.bots.momento_magico.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
from brasmoto_bots.bots.momento_magico.dominio.objetos_de_valor.resultado_da_etapa import ResultadoDaEtapa
from brasmoto_bots.shared.exceptions import first_line
from brasmoto_bots.shared.logging import get_logger, log_event
from brasmoto_bots.shared.observability.execution import execution_scope

_log = get_logger(__name__)

_NIVEL_POR_STATUS = {
    StatusDaEtapa.SUCESSO: logging.INFO,
    StatusDaEtapa.JA_CONCLUIDO: logging.INFO,
    StatusDaEtapa.AGUARDANDO_VENDEDOR: logging.INFO,
    StatusDaEtapa.FALHA: logging.WARNING,
    StatusDaEtapa.BLOQUEADO: logging.WARNING,
    StatusDaEtapa.ERRO: logging.ERROR,
}

Etapa = Callable[[], ResultadoDaEtapa]


class CasoDeUsoMomentoMagico:
    def __init__(self, portal: PortalDeTreinamento, curso: CursoMomentoMagico) -> None:
        self._portal = portal
        self._curso = curso

    def _etapas_do_chassi(self, chassi: str) -> tuple[tuple[EtapaMomentoMagico, Etapa], ...]:
        return (
            (EtapaMomentoMagico.MATRICULA, lambda: self._curso.matricular(chassi)),
            (EtapaMomentoMagico.VIDEO, self._curso.assistir_video),
            (EtapaMomentoMagico.ABERTURA_DA_AVALIACAO, self._curso.abrir_avaliacao),
            (EtapaMomentoMagico.RESPOSTA_DA_AVALIACAO, self._curso.responder_avaliacao),
            (EtapaMomentoMagico.ENVIO_DA_AVALIACAO, self._curso.enviar_avaliacao),
            (EtapaMomentoMagico.VERIFICACAO_DA_CONCLUSAO, self._curso.verificar_conclusao),
        )

    def executar(self, requisicao: RequisicaoMomentoMagico) -> RespostaMomentoMagico:
        with execution_scope(requisicao.id_execucao):
            log_event(_log, logging.INFO, "lote.iniciado", total=len(requisicao.chassis))
            inicio = time.monotonic()
            itens: list[RespostaDoChassi] = []
            pendentes = list(requisicao.chassis)

            login = _executar_etapa(EtapaMomentoMagico.LOGIN, lambda: self._realizar_login(requisicao))
            if login.sucesso:
                while pendentes:
                    chassi = pendentes.pop(0)
                    item = self._processar_chassi(chassi, primeiro=not itens)
                    itens.append(item)
                    if item.status.interrompe_o_lote:
                        break

            resposta = RespostaMomentoMagico(
                id_execucao=requisicao.id_execucao,
                login=login,
                itens=tuple(itens),
                nao_processados=tuple(str(c) for c in pendentes),
                duracao_ms=int((time.monotonic() - inicio) * 1000),
            )
            log_event(
                _log,
                logging.INFO if resposta.sucesso else logging.WARNING,
                "lote.finalizado",
                login=login.status.name,
                total=len(requisicao.chassis),
                concluidos=resposta.contar(StatusDaEtapa.SUCESSO),
                ja_concluidos=resposta.contar(StatusDaEtapa.JA_CONCLUIDO),
                falhas=resposta.falhas,
                nao_processados=len(resposta.nao_processados),
                duracao_ms=resposta.duracao_ms,
            )
            return resposta

    def _realizar_login(self, requisicao: RequisicaoMomentoMagico) -> ResultadoDaEtapa:
        return self._portal.realizar_login(requisicao.credenciais)

    def _processar_chassi(self, chassi: str, primeiro: bool) -> RespostaDoChassi:
        log_event(_log, logging.INFO, "chassi.iniciado", chassi=str(chassi))
        inicio = time.monotonic()
        concluidas: list[EtapaMomentoMagico] = []
        resultado: ResultadoDaEtapa | None = None
        etapa = EtapaMomentoMagico.MATRICULA

        if not primeiro:
            try:
                self._curso.voltar_ao_inicio()
            except Exception as exc:
                resultado = ResultadoDaEtapa(
                    StatusDaEtapa.BLOQUEADO,
                    f"Não foi possível voltar à página inicial com segurança "
                    f"({type(exc).__name__}: {first_line(exc)}); o lote foi interrompido.",
                )

        if resultado is None:
            for etapa, executar in self._etapas_do_chassi(chassi):
                resultado = _executar_etapa(etapa, executar, chassi)
                if not resultado.sucesso:
                    break
                concluidas.append(etapa)

        if resultado.sucesso and etapa is not EtapaMomentoMagico.VERIFICACAO_DA_CONCLUSAO:
            resultado = ResultadoDaEtapa(
                StatusDaEtapa.ERRO,
                "O fluxo terminou antes da verificação da conclusão.",
            )

        item = RespostaDoChassi(
            chassi=str(chassi),
            status=resultado.status,
            etapa=etapa,
            etapas_concluidas=tuple(concluidas),
            mensagem=resultado.mensagem,
            duracao_ms=int((time.monotonic() - inicio) * 1000),
        )
        log_event(
            _log,
            _NIVEL_POR_STATUS[item.status],
            "chassi.finalizado",
            chassi=item.chassi,
            status=item.status.name,
            etapa=item.etapa.value,
            duracao_ms=item.duracao_ms,
            mensagem=item.mensagem,
        )
        return item


def _executar_etapa(
    etapa: EtapaMomentoMagico,
    executar: Etapa,
    chassi: str | None = None,
) -> ResultadoDaEtapa:
    campos = {"etapa": etapa.value} | ({"chassi": str(chassi)} if chassi else {})
    log_event(_log, logging.DEBUG, "etapa.iniciada", **campos)
    inicio = time.monotonic()
    try:
        resultado = executar()
    except Exception as exc:
        resultado = ResultadoDaEtapa(StatusDaEtapa.ERRO, f"{type(exc).__name__}: {first_line(exc)}")

    log_event(
        _log,
        _NIVEL_POR_STATUS[resultado.status],
        "etapa.finalizada",
        **campos,
        status=resultado.status.name,
        duracao_ms=int((time.monotonic() - inicio) * 1000),
        mensagem=resultado.mensagem,
    )
    return resultado

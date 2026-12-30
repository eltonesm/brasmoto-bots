from __future__ import annotations

import logging
from collections.abc import Sequence

from brasmoto_bots.bots.momento_magico.aplicacao.dto.respostas.resposta_do_chassi import RespostaDoChassi
from brasmoto_bots.bots.momento_magico.aplicacao.dto.respostas.resposta_momento_magico import RespostaMomentoMagico
from brasmoto_bots.bots.momento_magico.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
from brasmoto_bots.bots.momento_magico.controller.request.solicitacao_execucao import ChassiSolicitado
from brasmoto_bots.bots.momento_magico.controller.response.momento_magico_response import (
    ResultadoExecucao,
    ResultadoVeiculo,
    StatusExecucao,
    StatusVeiculo,
)
from brasmoto_bots.shared.logging import get_logger, log_event

_log = get_logger(__name__)

_RESULTADO_POR_STATUS = {
    StatusDaEtapa.SUCESSO: StatusVeiculo.CONCLUIDO,
    StatusDaEtapa.JA_CONCLUIDO: StatusVeiculo.CONCLUIDO,
    StatusDaEtapa.AGUARDANDO_VENDEDOR: StatusVeiculo.ERRO,
    StatusDaEtapa.FALHA: StatusVeiculo.ERRO,
    StatusDaEtapa.BLOQUEADO: StatusVeiculo.ERRO,
    StatusDaEtapa.ERRO: StatusVeiculo.ERRO,
}

NAO_PROCESSADO = "Não processado nesta execução; o chassi continua disponível para uma próxima execução."


def resultado_de_falha_geral(chassis: Sequence[ChassiSolicitado], mensagem: str) -> ResultadoExecucao:
    veiculos = [ResultadoVeiculo(veiculo_id=c.veiculo_id, chassi=c.chassi, status=StatusVeiculo.ERRO,
                                 mensagem=mensagem) for c in chassis]
    return _consolidar(StatusExecucao.ERRO, mensagem, veiculos)


def resultado_de_loja_sem_conta(chassis: Sequence[ChassiSolicitado], loja: str) -> ResultadoExecucao:
    mensagem = f"Sem conta cadastrada para a loja {loja}."
    veiculos = [_veiculo(c, StatusVeiculo.ERRO, mensagem) for c in chassis]
    return _consolidar(StatusExecucao.ERRO, mensagem, veiculos)


def resultado_de_chassis_invalidos(chassis: Sequence[ChassiSolicitado],
                                   invalidos: dict[str, str]) -> ResultadoExecucao:
    veiculos = [_veiculo(c, StatusVeiculo.ERRO, invalidos[c.chassi]) for c in chassis]
    return _consolidar(StatusExecucao.CONCLUIDO, "Nenhum chassi válido para processar.", veiculos)


def resultado_da_resposta(chassis: Sequence[ChassiSolicitado], resposta: RespostaMomentoMagico,
                          invalidos: dict[str, str]) -> ResultadoExecucao:
    itens = {item.chassi: item for item in resposta.itens}
    status_do_lote = resposta.login.status
    veiculos = [_resultado_do_chassi(c, itens.get(_normalizado(c.chassi)), invalidos, status_do_lote,
                                     resposta.login.mensagem) for c in chassis]
    status = StatusExecucao.CONCLUIDO if status_do_lote is StatusDaEtapa.SUCESSO else StatusExecucao.ERRO
    mensagem = (resposta.login.mensagem if not resposta.login.sucesso
                else f"Execução finalizada em {resposta.duracao_ms // 1000}s.")
    return _consolidar(status, mensagem, veiculos)


def _resultado_do_chassi(solicitado: ChassiSolicitado, item: RespostaDoChassi | None, invalidos: dict[str, str],
                         status_do_lote: StatusDaEtapa, mensagem_do_lote: str) -> ResultadoVeiculo:
    if solicitado.chassi in invalidos:
        return _veiculo(solicitado, StatusVeiculo.ERRO, invalidos[solicitado.chassi])
    if item is not None:
        if item.status is StatusDaEtapa.JA_CONCLUIDO:
            log_event(_log, logging.INFO, "resultado.ja_cadastrado_considerado_concluido",
                      veiculo_id=solicitado.veiculo_id, chassi=solicitado.chassi, mensagem=item.mensagem)
        return _veiculo(solicitado, _RESULTADO_POR_STATUS[item.status],
                        f"[{item.etapa.value}] {item.mensagem}")
    if status_do_lote is not StatusDaEtapa.SUCESSO:
        return _veiculo(solicitado, StatusVeiculo.ERRO, f"[login] {mensagem_do_lote}")
    return _veiculo(solicitado, StatusVeiculo.ERRO, NAO_PROCESSADO)


def _veiculo(solicitado: ChassiSolicitado, status: StatusVeiculo, mensagem: str) -> ResultadoVeiculo:
    return ResultadoVeiculo(veiculo_id=solicitado.veiculo_id, chassi=solicitado.chassi, status=status,
                              mensagem=mensagem)


def _consolidar(status: StatusExecucao, mensagem: str, veiculos: list[ResultadoVeiculo]) -> ResultadoExecucao:
    concluidos = sum(1 for v in veiculos if v.status is StatusVeiculo.CONCLUIDO)
    erros = sum(1 for v in veiculos if v.status is StatusVeiculo.ERRO)
    return ResultadoExecucao(status=status, quantidade_processada=len(veiculos), quantidade_concluida=concluidos,
                               quantidade_erro=erros, mensagem=mensagem, veiculos=veiculos)


def _normalizado(chassi: str) -> str:
    return "".join(chassi.split()).upper()

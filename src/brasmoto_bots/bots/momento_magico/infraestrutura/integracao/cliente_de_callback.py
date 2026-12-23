from __future__ import annotations

import logging
import time
import urllib.error
import urllib.request
from collections.abc import Callable

from brasmoto_bots.bots.momento_magico.configuracoes import ConfiguracoesIntegracao
from brasmoto_bots.bots.momento_magico.controller.response.momento_magico_response import ResultadoExecucao
from brasmoto_bots.shared.exceptions import first_line
from brasmoto_bots.shared.logging import get_logger, log_event

_log = get_logger(__name__)


class ClienteDeCallback:
    def __init__(self, configuracoes: ConfiguracoesIntegracao,
                 esperar: Callable[[float], None] = time.sleep) -> None:
        self._c = configuracoes
        self._esperar = esperar

    def enviar(self, url: str, resultado: ResultadoExecucao) -> bool:
        corpo = resultado.model_dump_json(by_alias=True).encode("utf-8")
        for tentativa in range(1, self._c.tentativas_callback + 1):
            try:
                status = self._postar(url, corpo)
                log_event(_log, logging.INFO, "callback.enviado", tentativa=tentativa, http=status,
                          status=resultado.status.value, processados=resultado.quantidade_processada)
                return True
            except urllib.error.HTTPError as exc:
                detalhe = exc.read().decode("utf-8", errors="replace")[:500]
                log_event(_log, logging.WARNING, "callback.recusado", tentativa=tentativa, http=exc.code,
                          detalhe=detalhe)
                if 400 <= exc.code < 500 and exc.code not in (408, 429):
                    return False
            except Exception as exc:
                log_event(_log, logging.WARNING, "callback.falhou", tentativa=tentativa,
                          erro=type(exc).__name__, mensagem=first_line(exc))
            if tentativa < self._c.tentativas_callback:
                self._esperar(self._c.intervalo_callback_s * tentativa)
        log_event(_log, logging.ERROR, "callback.desistiu", tentativas=self._c.tentativas_callback)
        return False

    def _postar(self, url: str, corpo: bytes) -> int:
        requisicao = urllib.request.Request(url, data=corpo, method="POST",
                                            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(requisicao, timeout=self._c.tempo_limite_callback_s) as resposta:
            return resposta.status

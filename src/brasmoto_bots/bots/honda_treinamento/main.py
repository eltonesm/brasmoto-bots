from __future__ import annotations

import argparse
import sys
from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from brasmoto_bots.bots.honda_treinamento.aplicacao.casos_de_uso.caso_de_uso_login import CasoDeUsoLogin
from brasmoto_bots.bots.honda_treinamento.aplicacao.casos_de_uso.caso_de_uso_momento_magico import (
    CasoDeUsoMomentoMagico,
)
from brasmoto_bots.bots.honda_treinamento.aplicacao.contratos.entrada.processar_momento_magico import (
    ProcessarMomentoMagico,
)
from brasmoto_bots.bots.honda_treinamento.aplicacao.contratos.entrada.realizar_login import RealizarLogin
from brasmoto_bots.bots.honda_treinamento.configuracoes import Configuracoes
from brasmoto_bots.bots.honda_treinamento.infraestrutura.navegador.sessao_do_navegador import SessaoDoNavegador
from brasmoto_bots.bots.honda_treinamento.infraestrutura.portal.paginas_momento_magico import PaginasMomentoMagico
from brasmoto_bots.bots.honda_treinamento.infraestrutura.portal.portal_academia import PortalAcademia
from brasmoto_bots.bots.honda_treinamento.interfaces.cli import comando_login, comando_momento_magico
from brasmoto_bots.shared.exceptions import ConfigError
from brasmoto_bots.shared.logging import configure_logging, get_logger

SAIDA_ERRO_DE_CONFIGURACAO = 2

_log = get_logger("honda_treinamento")


@contextmanager
def montar_caso_de_uso_login(configuracoes: Configuracoes) -> Iterator[RealizarLogin]:
    with SessaoDoNavegador(configuracoes) as pagina:
        yield CasoDeUsoLogin(PortalAcademia(pagina, configuracoes))


@contextmanager
def montar_caso_de_uso_momento_magico(configuracoes: Configuracoes) -> Iterator[ProcessarMomentoMagico]:
    with SessaoDoNavegador(configuracoes) as pagina:
        yield CasoDeUsoMomentoMagico(PortalAcademia(pagina, configuracoes),
                                     PaginasMomentoMagico(pagina, configuracoes),
                                     configuracoes.momento_magico.gabarito)


def _ler_argumentos(argumentos: Sequence[str]) -> argparse.Namespace:
    analisador = argparse.ArgumentParser(prog="honda_treinamento",
                                         description="Bot da Academia de Vendas Honda.")
    comandos = analisador.add_subparsers(dest="comando")
    comandos.add_parser("login", help="somente login (padrão quando nenhum comando é informado)")
    momento = comandos.add_parser(
        "momento-magico",
        help="login uma vez e, para cada chassi: matrícula, vídeo, avaliação e verificação da conclusão")
    momento.add_argument("chassis", nargs="+",
                         help="números de chassi (VIN) de 17 caracteres, processados na ordem informada")
    return analisador.parse_args(list(argumentos))


def main(argumentos: Sequence[str] = ()) -> int:
    argumentos_lidos = _ler_argumentos(argumentos)
    configure_logging()
    try:
        configuracoes = Configuracoes.carregar()
    except ConfigError as exc:
        _log.error("[ERRO DE CONFIGURAÇÃO] %s", exc)
        return SAIDA_ERRO_DE_CONFIGURACAO
    if argumentos_lidos.comando == "momento-magico":
        return comando_momento_magico.executar(configuracoes, argumentos_lidos.chassis,
                                               lambda: montar_caso_de_uso_momento_magico(configuracoes))
    return comando_login.executar(configuracoes, lambda: montar_caso_de_uso_login(configuracoes))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

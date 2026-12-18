"""Ponto de entrada e raiz de composição do bot honda_treinamento.

Execução (com src no PYTHONPATH):
  python -m brasmoto_bots.bots.honda_treinamento.main                          somente login
  python -m brasmoto_bots.bots.honda_treinamento.main momento-magico CHASSI [CHASSI ...]

O nome main.py e a função main() seguem a convenção do Python para o ponto de entrada, como o
`public static void main` do Java.

Raiz de composição e injeção de dependências
--------------------------------------------
Este é o único módulo que conhece os adaptadores concretos (SessaoDoNavegador, PortalAcademia,
PaginasMomentoMagico). Ele os cria e os passa aos construtores dos casos de uso, que só conhecem
os contratos. No Spring, o contêiner faz isso sozinho com @Autowired/@Bean; aqui a "fiação" é
escrita à mão, em poucas linhas, sem framework. O benefício é o mesmo: os testes trocam os
adaptadores por dublês (veja tests/unit/bots/honda_treinamento/test_configuracoes.py).

Uma futura entrada HTTP ou por fila reaproveita montar_caso_de_uso_login e
montar_caso_de_uso_momento_magico da mesma forma.
"""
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


# @contextmanager transforma uma função geradora em um gerenciador de contexto (usável em
# `with`), sem escrever uma classe com __enter__/__exit__ (veja sessao_do_navegador.py).
# O código antes do `yield` roda ao entrar no `with`; o valor do `yield` vai para a variável
# após `as`; o código depois do `yield` (aqui, o fechamento do navegador pelo `with` interno)
# roda ao sair, mesmo se houver exceção.
@contextmanager
def montar_caso_de_uso_login(configuracoes: Configuracoes) -> Iterator[RealizarLogin]:
    """Abre uma sessão de navegador e entrega o caso de uso de login ligado ao PortalAcademia.

    Parâmetros:
        configuracoes: as configurações da execução.

    Retorna:
        (via yield) o caso de uso pronto; o navegador fecha ao sair do `with`.

    Exceções:
        FalhaAoAbrirNavegador: se o navegador não puder ser iniciado.
    """
    with SessaoDoNavegador(configuracoes) as pagina:
        yield CasoDeUsoLogin(PortalAcademia(pagina, configuracoes))


@contextmanager
def montar_caso_de_uso_momento_magico(configuracoes: Configuracoes) -> Iterator[ProcessarMomentoMagico]:
    """Abre uma sessão de navegador e entrega o caso de uso do Momento Mágico.

    O login e as páginas do curso usam a mesma página, para que o curso rode na sessão já
    autenticada.

    Parâmetros:
        configuracoes: as configurações da execução.

    Retorna:
        (via yield) o caso de uso pronto; o navegador fecha ao sair do `with`.

    Exceções:
        FalhaAoAbrirNavegador: se o navegador não puder ser iniciado.
    """
    with SessaoDoNavegador(configuracoes) as pagina:
        yield CasoDeUsoMomentoMagico(PortalAcademia(pagina, configuracoes),
                                     PaginasMomentoMagico(pagina, configuracoes),
                                     configuracoes.momento_magico.gabarito)


def _ler_argumentos(argumentos: Sequence[str]) -> argparse.Namespace:
    """Interpreta a linha de comando com argparse (biblioteca padrão do Python).

    Parâmetros:
        argumentos: os argumentos após o nome do programa.

    Retorna:
        O comando (`comando`) e, no Momento Mágico, a lista `chassis`.

    Exceções:
        SystemExit com código 2 em erro de uso (por exemplo, momento-magico sem chassi).
    """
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
    """Lê os argumentos e as configurações e executa o comando escolhido.

    Parâmetros:
        argumentos: argumentos da linha de comando. O padrão vazio executa o login (e evita ler
            os argumentos do próprio executor de testes).

    Retorna:
        O código de saída: 0 sucesso, 1 falha, 2 erro de configuração.
    """
    argumentos_lidos = _ler_argumentos(argumentos)  # erros de uso encerram com código 2 (argparse)
    configure_logging()
    try:
        configuracoes = Configuracoes.carregar()
    except ConfigError as exc:
        _log.error("[ERRO DE CONFIGURAÇÃO] %s", exc)
        return SAIDA_ERRO_DE_CONFIGURACAO
    if argumentos_lidos.comando == "momento-magico":
        # lambda adia a montagem: o comando decide quando abrir o navegador (depois de validar
        # os chassis).
        return comando_momento_magico.executar(configuracoes, argumentos_lidos.chassis,
                                               lambda: montar_caso_de_uso_momento_magico(configuracoes))
    return comando_login.executar(configuracoes, lambda: montar_caso_de_uso_login(configuracoes))


# __name__ vale "__main__" somente quando o arquivo é executado diretamente (python -m ...main);
# ao ser importado (por exemplo, pelos testes), este bloco não roda.
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

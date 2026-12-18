"""SessaoDoNavegador: abre o navegador para uma execução e garante que ele seja fechado.

Por que existe: o navegador é um recurso externo caro (um processo do Chrome). Ele precisa ser
fechado mesmo quando a execução falha no meio, senão processos ficam abertos na máquina.

Quem usa: main.py, em `with SessaoDoNavegador(configuracoes) as pagina:`. A mesma página (Page
do Playwright) é entregue ao PortalAcademia e às PaginasMomentoMagico, para que o curso rode na
sessão já autenticada pelo login.

`with`, __enter__ e __exit__ (gerenciador de contexto)
-----------------------------------------------------
Uma classe com __enter__ e __exit__ pode ser usada em `with`. Equivale ao try-with-resources do
Java com AutoCloseable:

    with SessaoDoNavegador(c) as pagina:      try (var sessao = new SessaoDoNavegador(c)) {
        ...                                       var pagina = sessao.abrir(); ...
                                              }

__enter__ roda ao entrar no bloco e o que ele devolve vai para a variável após `as`. __exit__
roda SEMPRE ao sair do bloco: no fim normal, em uma exceção ou em um Ctrl+C.
"""
from __future__ import annotations

from types import TracebackType

from playwright.sync_api import Browser, Page, Playwright, sync_playwright

from brasmoto_bots.bots.honda_treinamento.configuracoes import Configuracoes
from brasmoto_bots.shared.exceptions import BrasmotoError, first_line


class FalhaAoAbrirNavegador(BrasmotoError):
    """Lançada quando o navegador não pode ser iniciado (por exemplo, canal não instalado).

    Herda de BrasmotoError para que a linha de comando mostre uma mensagem clara (bot.falhou) em
    vez de um stack trace.
    """


class SessaoDoNavegador:
    """Gerenciador de contexto que abre o Chromium em um contexto limpo (sem sessão) e entrega uma Page.

    Cada execução começa deslogada: não há perfil do Chrome nem sessão salva em disco.
    """

    def __init__(self, configuracoes: Configuracoes) -> None:
        """Guarda as configurações; o navegador só é aberto em __enter__.

        Parâmetros:
            configuracoes: headless, canal, tempo limite e atraso entre ações.
        """
        self._configuracoes = configuracoes
        self._playwright: Playwright | None = None
        self._navegador: Browser | None = None

    def __enter__(self) -> Page:
        """Inicia o Playwright, abre o navegador e cria uma página nova.

        Retorna:
            A Page do Playwright, com o tempo limite padrão configurado.

        Exceções:
            FalhaAoAbrirNavegador: se o navegador não puder ser iniciado.
        """
        c = self._configuracoes
        try:
            self._playwright = sync_playwright().start()
            self._navegador = self._playwright.chromium.launch(
                headless=c.headless, channel=c.canal_navegador, slow_mo=c.atraso_entre_acoes_ms,
            )
            # BrowserContext é como uma janela anônima: cookies e armazenamento próprios.
            contexto = self._navegador.new_context()
            contexto.set_default_timeout(c.tempo_limite_ms)
            return contexto.new_page()
        except Exception as exc:
            self._fechar()
            # `raise ... from exc` encadeia as exceções: o traceback mostra a causa original,
            # como o construtor new RuntimeException(mensagem, causa) do Java.
            raise FalhaAoAbrirNavegador(
                f"Não foi possível iniciar o navegador (canal={c.canal_navegador}): "
                f"{first_line(exc)}") from exc
        except BaseException:
            # BaseException inclui KeyboardInterrupt (Ctrl+C): fecha o que já abriu e deixa a
            # interrupção seguir (`raise` sem argumento relança a mesma exceção).
            self._fechar()
            raise

    def __exit__(
        self,
        tipo_exc: type[BaseException] | None,
        exc: BaseException | None,
        rastreio: TracebackType | None,
    ) -> None:
        """Fecha o navegador ao sair do bloco `with`, com ou sem exceção.

        Parâmetros:
            tipo_exc, exc, rastreio: a exceção que encerrou o bloco, ou None. Como este método
                devolve None, a exceção (se houver) continua se propagando normalmente.
        """
        self._fechar()

    def _fechar(self) -> None:
        """Fecha o navegador (o contexto e a página fecham junto) e encerra o Playwright.

        Pode ser chamado mais de uma vez: cada recurso é liberado só uma vez.
        """
        if self._navegador:
            self._navegador.close()
            self._navegador = None
        if self._playwright:
            self._playwright.stop()
            self._playwright = None

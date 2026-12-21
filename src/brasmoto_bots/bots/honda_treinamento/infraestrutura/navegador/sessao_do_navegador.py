from __future__ import annotations

from types import TracebackType

from playwright.sync_api import Browser, Page, Playwright, sync_playwright

from brasmoto_bots.bots.honda_treinamento.configuracoes import Configuracoes
from brasmoto_bots.shared.exceptions import BrasmotoError, first_line


class FalhaAoAbrirNavegador(BrasmotoError):
    ...


class SessaoDoNavegador:
    def __init__(self, configuracoes: Configuracoes) -> None:
        self._configuracoes = configuracoes
        self._playwright: Playwright | None = None
        self._navegador: Browser | None = None

    def __enter__(self) -> Page:
        c = self._configuracoes
        try:
            self._playwright = sync_playwright().start()
            self._navegador = self._playwright.chromium.launch(
                headless=c.headless, channel=c.canal_navegador, slow_mo=c.atraso_entre_acoes_ms,
            )
            contexto = self._navegador.new_context()
            contexto.set_default_timeout(c.tempo_limite_ms)
            return contexto.new_page()
        except Exception as exc:
            self._fechar()
            raise FalhaAoAbrirNavegador(
                f"Não foi possível iniciar o navegador (canal={c.canal_navegador}): "
                f"{first_line(exc)}") from exc
        except BaseException:
            self._fechar()
            raise

    def __exit__(
        self,
        tipo_exc: type[BaseException] | None,
        exc: BaseException | None,
        rastreio: TracebackType | None,
    ) -> None:
        self._fechar()

    def _fechar(self) -> None:
        if self._navegador:
            self._navegador.close()
            self._navegador = None
        if self._playwright:
            self._playwright.stop()
            self._playwright = None

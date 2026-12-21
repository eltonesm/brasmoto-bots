from __future__ import annotations

import os

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout

from brasmoto_bots.bots.honda_treinamento.configuracoes import Configuracoes
from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_do_login import StatusDoLogin
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_do_login import ResultadoDoLogin
from brasmoto_bots.bots.honda_treinamento.dominio.regras import encontrar_palavra_de_bloqueio, encontrar_palavra_de_erro
from brasmoto_bots.shared.exceptions import first_line
from brasmoto_bots.shared.logging import get_logger

_log = get_logger(__name__)

_ELEMENTOS_DE_ERRO = ".ulp-input-error-message, [id^='error-element'], .ulp-error-info"

_WIDGET_CAPTCHA = "iframe[src*='recaptcha'], .g-recaptcha, .ulp-captcha"
_ESPERA_CAPTCHA_MS = 5_000
_ESPERA_CAPTCHA_PESSOA_MS = 120_000

_PASTA_PRINTS = "screenshots"


class PortalAcademia:
    def __init__(self, pagina: Page, configuracoes: Configuracoes) -> None:
        self._pagina = pagina
        self._c = configuracoes

    def realizar_login(self, credenciais: Credenciais) -> ResultadoDoLogin:
        try:
            self._pagina.goto(self._c.url_portal, wait_until="domcontentloaded")
            self._garantir_deslogado()
            if (bloqueio := self._detectar_bloqueio()):
                return ResultadoDoLogin(StatusDoLogin.BLOQUEADO, bloqueio)

            self._aceitar_cookies()
            self._digitar(self._c.seletor_usuario, credenciais.usuario)
            self._digitar(self._c.seletor_senha, credenciais.senha)
            self._pagina.locator(self._c.seletor_entrar).first.click()
            self._esperar_desfecho()

            resultado = self._avaliar_resultado()
            if resultado.status is StatusDoLogin.FALHA:
                resultado = ResultadoDoLogin(resultado.status, resultado.mensagem + self._diagnostico())
            return resultado
        except PlaywrightTimeout as exc:
            return ResultadoDoLogin(StatusDoLogin.ERRO, f"Tempo esgotado: {first_line(exc)}")
        except Exception as exc:
            return ResultadoDoLogin(StatusDoLogin.ERRO, f"{type(exc).__name__}: {first_line(exc)}")

    def _garantir_deslogado(self) -> None:
        if self._pagina.locator(self._c.seletor_senha).count():
            return
        try:
            self._pagina.wait_for_selector(self._c.seletor_senha, timeout=3_000)
            return
        except PlaywrightTimeout:
            pass
        self._pagina.wait_for_load_state("load")
        self._pagina.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
        self._pagina.context.clear_cookies()
        for tentativa in (1, 2):
            try:
                self._pagina.goto(self._c.url_portal, wait_until="domcontentloaded")
                break
            except Exception:
                if tentativa == 2:
                    raise
                self._pagina.wait_for_timeout(1_000)

    def _aceitar_cookies(self) -> None:
        if not self._c.seletor_cookies:
            return
        botao = self._pagina.locator(self._c.seletor_cookies).first
        try:
            botao.wait_for(state="visible", timeout=15_000)
            botao.click()
        except PlaywrightTimeout:
            pass

    def _digitar(self, seletor: str, valor: str) -> None:
        campo = self._pagina.locator(seletor).first
        if self._c.atraso_digitacao_ms <= 0:
            campo.fill(valor)
            return
        campo.click()
        campo.fill("")
        campo.press_sequentially(valor, delay=self._c.atraso_digitacao_ms)

    def _diagnostico(self) -> str:
        textos = [t.strip() for t in self._pagina.locator(_ELEMENTOS_DE_ERRO).all_inner_texts() if t.strip()]
        os.makedirs(_PASTA_PRINTS, exist_ok=True)
        caminho = os.path.join(_PASTA_PRINTS, "login_falhou.png")
        self._pagina.screenshot(path=caminho)
        mostradas = f" Mensagens do portal: {' | '.join(textos)}." if textos else ""
        return f"{mostradas} Print: {caminho}"

    def _esperar_desfecho(self) -> None:
        try:
            self._pagina.wait_for_function(
                """([senha, erro]) => !document.querySelector(senha)
                    || document.querySelector(erro)""",
                arg=[self._c.seletor_senha, _ELEMENTOS_DE_ERRO],
            )
        except PlaywrightTimeout:
            pass

    def _texto_da_pagina(self) -> str:
        try:
            return self._pagina.inner_text("body")
        except Exception:
            return ""

    def _captcha_pendente(self) -> bool:
        if not self._pagina.locator(_WIDGET_CAPTCHA).count():
            return False
        script = ("() => { const i = document.querySelector(\"input[name='captcha']\");"
                  " return !i || i.value !== ''; }")
        try:
            self._pagina.wait_for_function(script, timeout=_ESPERA_CAPTCHA_MS)
            return False
        except PlaywrightTimeout:
            pass
        if self._c.headless:
            return True
        _log.warning(">>> Verificação humana necessária: conclua-a na janela do navegador. "
                     "Aguardando até %ss ...", _ESPERA_CAPTCHA_PESSOA_MS // 1000)
        try:
            self._pagina.wait_for_function(script, timeout=_ESPERA_CAPTCHA_PESSOA_MS)
            return False
        except PlaywrightTimeout:
            return True

    def _detectar_bloqueio(self) -> str | None:
        if self._captcha_pendente():
            return "O CAPTCHA não se resolveu sozinho. Parando; conclua-o manualmente."
        if (palavra := encontrar_palavra_de_bloqueio(self._texto_da_pagina())):
            return f"Verificação adicional detectada ('{palavra}'). Parando."
        return None

    def _avaliar_resultado(self) -> ResultadoDoLogin:
        if (bloqueio := self._detectar_bloqueio()):
            return ResultadoDoLogin(StatusDoLogin.BLOQUEADO, bloqueio)

        if self._c.seletor_sucesso:
            if self._pagina.locator(self._c.seletor_sucesso).count():
                return ResultadoDoLogin(StatusDoLogin.SUCESSO, f"Login OK. URL atual: {self._pagina.url}")
            return ResultadoDoLogin(StatusDoLogin.FALHA, "Elemento de sucesso não encontrado após o login.")

        if (palavra := encontrar_palavra_de_erro(self._texto_da_pagina())):
            return ResultadoDoLogin(StatusDoLogin.FALHA, f"O portal informou um erro ('{palavra}').")
        if self._pagina.locator(self._c.seletor_senha).count():
            return ResultadoDoLogin(StatusDoLogin.FALHA, "O formulário de login continua visível após o envio.")
        try:
            self._pagina.wait_for_url(lambda url: "login" not in url.lower(), timeout=15_000)
        except PlaywrightTimeout:
            return ResultadoDoLogin(StatusDoLogin.FALHA,
                                    f"Formulário enviado, mas ainda em uma URL de login: {self._pagina.url}")
        return ResultadoDoLogin(StatusDoLogin.SUCESSO, f"Login OK. URL atual: {self._pagina.url}")

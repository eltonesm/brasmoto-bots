"""Adaptador PortalAcademia: implementa PortalDeTreinamento no portal Academia de Vendas Honda.

Por que existe: é aqui que o login acontece de fato, com Playwright. O caso de uso só conhece o
contrato PortalDeTreinamento (aplicacao/contratos/saida/portal_de_treinamento.py).

Como funciona: abre o portal, descarta uma sessão anterior, verifica CAPTCHA/MFA, aceita os
cookies, digita usuário e senha, clica em Entrar e classifica o que a página mostra com as
regras do domínio (dominio/regras.py).

Segurança: CAPTCHA e MFA nunca são contornados. Com o navegador visível, o bot apenas espera
uma pessoa resolvê-los; sem janela, devolve BLOQUEADO.

Quem usa: main.py cria o adaptador e o injeta no CasoDeUsoLogin e no CasoDeUsoMomentoMagico.
"""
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

# Elementos genéricos de mensagem de erro; ainda não validados neste portal (nenhum login com
# erro foi testado nele).
_ELEMENTOS_DE_ERRO = ".ulp-input-error-message, [id^='error-element'], .ulp-error-info"

_WIDGET_CAPTCHA = "iframe[src*='recaptcha'], .g-recaptcha, .ulp-captcha"
_ESPERA_CAPTCHA_MS = 5_000            # tempo para o CAPTCHA se resolver sozinho
_ESPERA_CAPTCHA_PESSOA_MS = 120_000   # tempo para uma pessoa resolvê-lo na janela

_PASTA_PRINTS = "screenshots"


class PortalAcademia:
    """Implementa PortalDeTreinamento sobre uma Page do Playwright."""

    def __init__(self, pagina: Page, configuracoes: Configuracoes) -> None:
        """Recebe a página já aberta pela SessaoDoNavegador.

        Parâmetros:
            pagina: a Page do Playwright compartilhada pela execução.
            configuracoes: URL do portal, seletores e tempos.
        """
        self._pagina = pagina
        self._c = configuracoes

    def realizar_login(self, credenciais: Credenciais) -> ResultadoDoLogin:
        """Entra no portal com as credenciais (contrato em PortalDeTreinamento).

        Parâmetros:
            credenciais: usuário e senha do vendedor.

        Retorna:
            O ResultadoDoLogin; falhas técnicas viram ERRO em vez de exceção.
        """
        try:
            self._pagina.goto(self._c.url_portal, wait_until="domcontentloaded")
            self._garantir_deslogado()
            # Operador walrus `:=`: atribui o resultado a `bloqueio` e já o testa no if. Sem ele
            # seriam duas linhas: bloqueio = self._detectar_bloqueio(); if bloqueio: ...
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
        except Exception as exc:  # noqa: BLE001 - qualquer falha técnica vira ERRO
            return ResultadoDoLogin(StatusDoLogin.ERRO, f"{type(exc).__name__}: {first_line(exc)}")

    def _garantir_deslogado(self) -> None:
        """Se o portal redirecionou uma sessão existente para fora do formulário, descarta a sessão.

        Espera até 3 s pelo campo de senha; se ele não aparecer, limpa o armazenamento e os
        cookies e abre o portal de novo (até duas tentativas).

        Exceções:
            A exceção da navegação, se a segunda tentativa também falhar.
        """
        if self._pagina.locator(self._c.seletor_senha).count():
            return
        try:
            self._pagina.wait_for_selector(self._c.seletor_senha, timeout=3_000)
            return
        except PlaywrightTimeout:
            pass
        self._pagina.wait_for_load_state("load")  # deixa um redirecionamento em curso terminar
        self._pagina.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
        self._pagina.context.clear_cookies()
        for tentativa in (1, 2):
            try:
                self._pagina.goto(self._c.url_portal, wait_until="domcontentloaded")
                break
            except Exception:  # noqa: BLE001 - ERR_ABORTED quando um redirecionamento ainda está em curso
                if tentativa == 2:
                    raise
                self._pagina.wait_for_timeout(1_000)

    def _aceitar_cookies(self) -> None:
        """Fecha o banner de cookies, cuja camada impediria os cliques (seletores.cookies)."""
        if not self._c.seletor_cookies:
            return
        botao = self._pagina.locator(self._c.seletor_cookies).first
        try:
            botao.wait_for(state="visible", timeout=15_000)
            botao.click()
        except PlaywrightTimeout:
            pass  # o banner não apareceu desta vez

    def _digitar(self, seletor: str, valor: str) -> None:
        """Preenche um campo; digita tecla a tecla quando atraso_digitacao_ms > 0 (para acompanhar).

        Parâmetros:
            seletor: seletor CSS do campo.
            valor: texto a digitar (nunca registrado em log).
        """
        campo = self._pagina.locator(seletor).first
        if self._c.atraso_digitacao_ms <= 0:
            campo.fill(valor)
            return
        campo.click()
        campo.fill("")
        campo.press_sequentially(valor, delay=self._c.atraso_digitacao_ms)

    def _diagnostico(self) -> str:
        """Mensagens de erro visíveis no portal e o caminho do print de tela (sem credenciais).

        Retorna:
            Texto a acrescentar à mensagem de FALHA.
        """
        textos = [t.strip() for t in self._pagina.locator(_ELEMENTOS_DE_ERRO).all_inner_texts() if t.strip()]
        os.makedirs(_PASTA_PRINTS, exist_ok=True)
        caminho = os.path.join(_PASTA_PRINTS, "login_falhou.png")
        self._pagina.screenshot(path=caminho)
        mostradas = f" Mensagens do portal: {' | '.join(textos)}." if textos else ""
        return f"{mostradas} Print: {caminho}"

    def _esperar_desfecho(self) -> None:
        """Espera o formulário de login sumir ou uma mensagem de erro aparecer.

        A espera é feita no navegador (wait_for_function avalia o JavaScript até ele ser
        verdadeiro); se o tempo acabar, _avaliar_resultado classifica o que estiver na tela.
        """
        try:
            self._pagina.wait_for_function(
                """([senha, erro]) => !document.querySelector(senha)
                    || document.querySelector(erro)""",
                arg=[self._c.seletor_senha, _ELEMENTOS_DE_ERRO],
            )
        except PlaywrightTimeout:
            pass

    def _texto_da_pagina(self) -> str:
        """Texto visível da página, ou vazio se ela não puder ser lida no momento.

        Retorna:
            O texto do <body>.
        """
        try:
            return self._pagina.inner_text("body")
        except Exception:  # noqa: BLE001
            return ""

    def _captcha_pendente(self) -> bool:
        """Indica se há um CAPTCHA na tela que não se resolveu sozinho.

        O bot apenas espera (por ele ou, com a janela visível, por uma pessoa); nunca interage
        com o CAPTCHA nem tenta contorná-lo.

        Retorna:
            True se o CAPTCHA continua pendente.
        """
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
        """Verifica CAPTCHA pendente ou palavras de verificação extra na página.

        Retorna:
            A explicação do bloqueio, ou None se não houver.
        """
        if self._captcha_pendente():
            return "O CAPTCHA não se resolveu sozinho. Parando; conclua-o manualmente."
        if (palavra := encontrar_palavra_de_bloqueio(self._texto_da_pagina())):
            return f"Verificação adicional detectada ('{palavra}'). Parando."
        return None

    def _avaliar_resultado(self) -> ResultadoDoLogin:
        """Classifica a página mostrada depois de enviar o login.

        Retorna:
            BLOQUEADO, FALHA ou SUCESSO, conforme a página.
        """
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
        # O portal é uma SPA e pode ainda estar redirecionando: o sucesso exige sair da rota de login.
        try:
            self._pagina.wait_for_url(lambda url: "login" not in url.lower(), timeout=15_000)
        except PlaywrightTimeout:
            return ResultadoDoLogin(StatusDoLogin.FALHA,
                                    f"Formulário enviado, mas ainda em uma URL de login: {self._pagina.url}")
        return ResultadoDoLogin(StatusDoLogin.SUCESSO, f"Login OK. URL atual: {self._pagina.url}")


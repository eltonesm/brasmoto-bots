# """PortalAcademia + SessaoDoNavegador contra uma página local que imita o formulário de login do portal.
#
# Navegador real, sem rede. O teste é pulado quando o navegador não pode ser iniciado.
# Canal: CANAL_NAVEGADOR_INTEGRACAO (padrão "chrome"; vazio = o Chromium que vem com o Playwright).
# """
# import os
# import tempfile
# import unittest
# from pathlib import Path
#
# from brasmoto_bots.bots.honda_treinamento.configuracoes import Configuracoes
# from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_do_login import StatusDoLogin
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
# from brasmoto_bots.bots.honda_treinamento.infraestrutura.navegador.sessao_do_navegador import (
#     FalhaAoAbrirNavegador,
#     SessaoDoNavegador,
# )
# from brasmoto_bots.bots.honda_treinamento.infraestrutura.portal.portal_academia import PortalAcademia
#
# # Chaves duplas {{ }} porque o texto passa por str.format (só {extra} é substituído).
# _PAGINA = """<!doctype html><html><body>
# <div id="banner"><button aria-label="Entendi" onclick="banner.remove()">Entendi</button></div>
# {extra}
# <form id="f">
#   <input name="login" type="text"><input name="senha" type="password">
#   <button type="submit" aria-label="Entrar">Entrar</button>
# </form>
# <p id="msg"></p>
# <script>
# f.addEventListener('submit', e => {{
#   e.preventDefault();
#   if (document.querySelector("[name=senha]").value === 'correta') {{
#     document.body.innerHTML = '<h1>Bem-vindo ao treinamento</h1>';
#   }} else {{
#     msg.textContent = 'Senha inválida';
#   }}
# }});
# </script></body></html>"""
#
#
# class PortalAcademiaLocalTest(unittest.TestCase):
#     def setUp(self) -> None:
#         self._pasta = tempfile.TemporaryDirectory()
#         self._pasta_anterior = os.getcwd()
#         os.chdir(self._pasta.name)  # os prints de falha vão para a pasta temporária
#
#     def tearDown(self) -> None:
#         os.chdir(self._pasta_anterior)
#         self._pasta.cleanup()
#
#     def _login(self, senha: str, extra: str = "") -> StatusDoLogin:
#         """Abre a página local, faz o login com a senha informada e devolve o status."""
#         arquivo = Path(self._pasta.name) / "portal.html"
#         arquivo.write_text(_PAGINA.format(extra=extra), encoding="utf-8")
#         configuracoes = Configuracoes(
#             url_portal=arquivo.as_uri(), usuario="u", senha="nao-usada", headless=True,
#             tempo_limite_ms=5_000, canal_navegador=os.getenv("CANAL_NAVEGADOR_INTEGRACAO", "chrome") or None)
#         try:
#             with SessaoDoNavegador(configuracoes) as pagina:
#                 return PortalAcademia(pagina, configuracoes).realizar_login(Credenciais("usuario", senha)).status
#         except FalhaAoAbrirNavegador as exc:
#             self.skipTest(str(exc))
#
#     def test_sucesso_quando_o_formulario_some(self) -> None:
#         self.assertIs(self._login("correta"), StatusDoLogin.SUCESSO)
#
#     def test_falha_quando_o_portal_recusa_a_senha(self) -> None:
#         self.assertIs(self._login("errada"), StatusDoLogin.FALHA)
#         self.assertTrue((Path(self._pasta.name) / "screenshots" / "login_falhou.png").is_file())
#
#     def test_bloqueado_quando_ha_verificacao_adicional(self) -> None:
#         status = self._login("correta", extra="<p>Informe o código de verificação enviado</p>")
#         self.assertIs(status, StatusDoLogin.BLOQUEADO)
#
#
# if __name__ == "__main__":
#     unittest.main()

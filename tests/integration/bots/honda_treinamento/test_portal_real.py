# """Confere a página de login real da Academia de Vendas Honda. Opcional: EXECUTAR_TESTES_PORTAL_REAL=1.
#
# Usa HONDA_PORTAL_URL do .env e abre um navegador VISÍVEL (o portal recusa navegadores headless).
# Aceita o aviso de cookies e confere os seletores do login. Nunca digita nem envia credenciais.
# """
# import os
# import unittest
# from dataclasses import replace
#
# from brasmoto_bots.bots.honda_treinamento.configuracoes import Configuracoes
# from brasmoto_bots.bots.honda_treinamento.infraestrutura.navegador.sessao_do_navegador import SessaoDoNavegador
#
#
# @unittest.skipUnless(os.getenv("EXECUTAR_TESTES_PORTAL_REAL") == "1",
#                      "defina EXECUTAR_TESTES_PORTAL_REAL=1 para executar")
# class PortalRealTest(unittest.TestCase):
#     def test_pagina_de_login_tem_os_seletores_configurados(self) -> None:
#         # dataclasses.replace cria uma cópia alterando só os campos informados (a original é frozen).
#         configuracoes = replace(Configuracoes.carregar(), headless=False, atraso_entre_acoes_ms=0)
#         with SessaoDoNavegador(configuracoes) as pagina:
#             pagina.goto(configuracoes.url_portal, wait_until="domcontentloaded")
#             pagina.locator(configuracoes.seletor_senha).first.wait_for(state="visible")
#             pagina.locator(configuracoes.seletor_cookies).first.click()
#             for nome in ("seletor_usuario", "seletor_senha", "seletor_entrar"):
#                 with self.subTest(seletor=nome):
#                     self.assertTrue(pagina.locator(getattr(configuracoes, nome)).first.is_visible())
#
#
# if __name__ == "__main__":
#     unittest.main()

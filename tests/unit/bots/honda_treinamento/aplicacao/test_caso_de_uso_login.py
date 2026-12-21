# """Testes do CasoDeUsoLogin com um dublê do PortalDeTreinamento (sem navegador)."""
# import logging
# import unittest
#
# from brasmoto_bots.bots.honda_treinamento.aplicacao.casos_de_uso.caso_de_uso_login import CasoDeUsoLogin
# from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.requisicoes.requisicao_de_login import RequisicaoDeLogin
# from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_do_login import StatusDoLogin
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_do_login import ResultadoDoLogin
# from brasmoto_bots.shared.logging import ExecutionIdFilter
#
# CREDENCIAIS = Credenciais("meu-login", "super-secreta")
#
#
# class _PortalFalso:
#     """Dublê do PortalDeTreinamento: devolve (ou lança) os desfechos na ordem recebida."""
#
#     def __init__(self, *desfechos: ResultadoDoLogin | Exception) -> None:
#         """Parâmetros:
#             desfechos: um por chamada de realizar_login; uma exceção é lançada em vez de devolvida.
#         """
#         self._desfechos = list(desfechos)
#         self.recebidas: list[Credenciais] = []
#
#     def realizar_login(self, credenciais: Credenciais) -> ResultadoDoLogin:
#         """Registra as credenciais e devolve o próximo desfecho."""
#         self.recebidas.append(credenciais)
#         desfecho = self._desfechos.pop(0)
#         if isinstance(desfecho, Exception):
#             raise desfecho
#         return desfecho
#
#
# class CasoDeUsoLoginTest(unittest.TestCase):
#     def test_devolve_o_resultado_do_portal(self) -> None:
#         portal = _PortalFalso(ResultadoDoLogin(StatusDoLogin.SUCESSO, "ok"))
#         requisicao = RequisicaoDeLogin(CREDENCIAIS)
#         with self.assertLogs(level="INFO"):
#             resposta = CasoDeUsoLogin(portal).executar(requisicao)
#         self.assertIs(resposta.status, StatusDoLogin.SUCESSO)
#         self.assertEqual(resposta.mensagem, "ok")
#         self.assertTrue(resposta.sucesso)
#         self.assertEqual(resposta.id_execucao, requisicao.id_execucao)
#         self.assertGreaterEqual(resposta.duracao_ms, 0)
#         self.assertEqual(portal.recebidas, [CREDENCIAIS])
#
#     def test_excecao_inesperada_vira_erro_mesmo_com_mensagem_vazia(self) -> None:
#         with self.assertLogs(level="WARNING"):
#             resposta = CasoDeUsoLogin(_PortalFalso(RuntimeError())).executar(RequisicaoDeLogin(CREDENCIAIS))
#         self.assertIs(resposta.status, StatusDoLogin.ERRO)
#         self.assertIn("RuntimeError", resposta.mensagem)
#         self.assertFalse(resposta.sucesso)
#
#     def test_execucao_com_falha_nao_impede_as_seguintes(self) -> None:
#         portal = _PortalFalso(RuntimeError("falhou"), ResultadoDoLogin(StatusDoLogin.BLOQUEADO, "captcha"),
#                               ResultadoDoLogin(StatusDoLogin.SUCESSO, "ok"))
#         caso_de_uso = CasoDeUsoLogin(portal)
#         with self.assertLogs(level="INFO"):
#             status = [caso_de_uso.executar(RequisicaoDeLogin(CREDENCIAIS)).status for _ in range(3)]
#         self.assertEqual(status, [StatusDoLogin.ERRO, StatusDoLogin.BLOQUEADO, StatusDoLogin.SUCESSO])
#
#     def test_cada_execucao_tem_o_proprio_id(self) -> None:
#         self.assertNotEqual(RequisicaoDeLogin(CREDENCIAIS).id_execucao, RequisicaoDeLogin(CREDENCIAIS).id_execucao)
#
#     def test_logs_estruturados_identificados_e_sem_credenciais(self) -> None:
#         requisicao = RequisicaoDeLogin(CREDENCIAIS, id_execucao="exec-42")
#         with self.assertLogs(level="INFO") as logs:
#             logging.getLogger().handlers[-1].addFilter(ExecutionIdFilter())
#             CasoDeUsoLogin(_PortalFalso(ResultadoDoLogin(StatusDoLogin.FALHA, "não"))).executar(requisicao)
#         self.assertTrue(all(r.execution_id == "exec-42" for r in logs.records))
#         saida = "\n".join(logs.output)
#         self.assertIn("login.iniciado", saida)
#         self.assertIn("login.finalizado status=FALHA", saida)
#         self.assertNotIn("meu-login", saida)
#         self.assertNotIn("super-secreta", saida)
#
#
# if __name__ == "__main__":
#     unittest.main()

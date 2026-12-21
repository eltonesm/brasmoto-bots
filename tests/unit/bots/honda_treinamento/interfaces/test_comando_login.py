# """Testes do comando `login` com um dublê do caso de uso (sem navegador)."""
# import unittest
# from collections.abc import Iterator
# from contextlib import contextmanager
#
# from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.requisicoes.requisicao_de_login import RequisicaoDeLogin
# from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_de_login import RespostaDeLogin
# from brasmoto_bots.bots.honda_treinamento.configuracoes import Configuracoes
# from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_do_login import StatusDoLogin
# from brasmoto_bots.bots.honda_treinamento.interfaces.cli import comando_login
# from brasmoto_bots.shared.exceptions import BrasmotoError
#
#
# def _configuracoes(headless: bool = True) -> Configuracoes:
#     """Configurações mínimas para o comando (credenciais falsas)."""
#     return Configuracoes(url_portal="https://portal.test", usuario="meu-login", senha="super-secreta",
#                          headless=headless)
#
#
# class _CasoDeUsoFalso:
#     """Dublê de RealizarLogin: devolve sempre o status configurado."""
#
#     def __init__(self, status: StatusDoLogin) -> None:
#         self.status = status
#         self.requisicoes: list[RequisicaoDeLogin] = []
#
#     def executar(self, requisicao: RequisicaoDeLogin) -> RespostaDeLogin:
#         """Registra a requisição e devolve uma resposta com o status configurado."""
#         self.requisicoes.append(requisicao)
#         return RespostaDeLogin(requisicao.id_execucao, self.status, "msg", 1)
#
#
# class ComandoLoginTest(unittest.TestCase):
#     def _executar(self, caso_de_uso: _CasoDeUsoFalso, configuracoes: Configuracoes, pausas: list[str]) -> int:
#         """Executa o comando com um fornecedor que entrega o dublê; as pausas vão para a lista."""
#         @contextmanager
#         def fornecedor() -> Iterator[_CasoDeUsoFalso]:
#             yield caso_de_uso
#
#         with self.assertLogs(level="INFO"):
#             return comando_login.executar(configuracoes, fornecedor, pausar=pausas.append)
#
#     def test_codigo_de_saida_segue_o_status(self) -> None:
#         esperado = {StatusDoLogin.SUCESSO: 0, StatusDoLogin.FALHA: 1,
#                     StatusDoLogin.BLOQUEADO: 1, StatusDoLogin.ERRO: 1}
#         for status, codigo in esperado.items():
#             with self.subTest(status=status):
#                 self.assertEqual(self._executar(_CasoDeUsoFalso(status), _configuracoes(), []), codigo)
#
#     def test_credenciais_vem_das_configuracoes(self) -> None:
#         caso_de_uso = _CasoDeUsoFalso(StatusDoLogin.SUCESSO)
#         self._executar(caso_de_uso, _configuracoes(), [])
#         self.assertEqual(caso_de_uso.requisicoes[0].credenciais.usuario, "meu-login")
#
#     def test_pausa_somente_com_navegador_visivel(self) -> None:
#         pausas: list[str] = []
#         self._executar(_CasoDeUsoFalso(StatusDoLogin.SUCESSO), _configuracoes(headless=True), pausas)
#         self.assertEqual(pausas, [])
#         self._executar(_CasoDeUsoFalso(StatusDoLogin.SUCESSO), _configuracoes(headless=False), pausas)
#         self.assertEqual(pausas, [comando_login.PROMPT_FECHAR])
#
#     def test_falha_conhecida_ao_abrir_e_informada_sem_lancar_excecao(self) -> None:
#         @contextmanager
#         def fornecedor_quebrado() -> Iterator[_CasoDeUsoFalso]:
#             raise BrasmotoError("navegador não instalado")
#             yield  # pragma: no cover
#
#         with self.assertLogs(level="ERROR") as logs:
#             codigo = comando_login.executar(_configuracoes(), fornecedor_quebrado, pausar=lambda _: None)
#         self.assertEqual(codigo, 1)
#         self.assertIn("bot.falhou", "\n".join(logs.output))
#
#
# if __name__ == "__main__":
#     unittest.main()

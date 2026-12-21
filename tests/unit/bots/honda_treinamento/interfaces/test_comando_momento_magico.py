# """Testes do comando `momento-magico`, do VendedorNoTerminal e da exibição do lote (sem navegador)."""
# import unittest
# from collections.abc import Iterator
# from contextlib import contextmanager
#
# from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.requisicoes.requisicao_momento_magico import (
#     RequisicaoMomentoMagico,
# )
# from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_do_chassi import RespostaDoChassi
# from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.respostas.resposta_momento_magico import (
#     RespostaMomentoMagico,
# )
# from brasmoto_bots.bots.honda_treinamento.configuracoes import Configuracoes
# from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.etapa_momento_magico import EtapaMomentoMagico
# from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_da_etapa import ResultadoDaEtapa
# from brasmoto_bots.bots.honda_treinamento.interfaces.cli import comando_momento_magico as comando
# from brasmoto_bots.shared.exceptions import BrasmotoError
#
# A, B = "9C2JC9610VR080192", "9C2KC2250VR201046"
#
#
# def _configuracoes(headless: bool = True) -> Configuracoes:
#     """Configurações mínimas para o comando (credenciais falsas)."""
#     return Configuracoes(url_portal="https://portal.test", usuario="meu-login", senha="super-secreta",
#                          headless=headless)
#
#
# class _CasoDeUsoFalso:
#     """Dublê de ProcessarMomentoMagico: um status por chassi, na ordem do lote.
#
#     Como o caso de uso real: com o gabarito completo não aciona ninguém; com o gabarito
#     incompleto, cada SUCESSO passa pela resposta manual do vendedor.
#     """
#
#     def __init__(self, *status: StatusDaEtapa, login: StatusDaEtapa = StatusDaEtapa.SUCESSO,
#                  gabarito_completo: bool = True) -> None:
#         self.status, self.login, self.gabarito_completo = status, login, gabarito_completo
#         self.requisicoes: list[RequisicaoMomentoMagico] = []
#         self.vendedores: list[object] = []
#
#     def executar(self, requisicao: RequisicaoMomentoMagico, vendedor=None,
#                  acompanhamento=None) -> RespostaMomentoMagico:
#         """Registra a requisição e o vendedor, avisa o acompanhamento e devolve a resposta montada."""
#         self.requisicoes.append(requisicao)
#         self.vendedores.append(vendedor)
#         itens = []
#         if acompanhamento:
#             acompanhamento.lote_iniciado(len(requisicao.chassis))
#         if self.login is StatusDaEtapa.SUCESSO:
#             for chassi, status in zip(requisicao.chassis, self.status):
#                 itens.append(RespostaDoChassi(str(chassi), status, EtapaMomentoMagico.VERIFICACAO_DA_CONCLUSAO,
#                                               (), f"msg {status.name}", 1))
#                 if acompanhamento:
#                     acompanhamento.chassi_finalizado(len(itens), itens[-1])
#                 if status is StatusDaEtapa.BLOQUEADO:
#                     break
#                 if status is StatusDaEtapa.SUCESSO and vendedor and not self.gabarito_completo:
#                     vendedor.responder_manualmente(str(chassi))
#         pendentes = tuple(str(c) for c in requisicao.chassis[len(itens):])
#         return RespostaMomentoMagico(requisicao.id_execucao, ResultadoDaEtapa(self.login, "l"),
#                                      tuple(itens), pendentes, 1)
#
#
# class ComandoMomentoMagicoTest(unittest.TestCase):
#     def _executar(self, caso_de_uso: _CasoDeUsoFalso, configuracoes: Configuracoes, pausas: list[str],
#                   chassis: tuple[str, ...] = (A,)) -> int:
#         """Executa o comando; registra em self.abriu se o "navegador" (fornecedor) foi aberto."""
#         abriu: list[bool] = []
#         self.linhas: list[str] = []  # o que foi escrito no terminal; "<navegador fechado>" marca a saída do with
#
#         @contextmanager
#         def fornecedor() -> Iterator[_CasoDeUsoFalso]:
#             abriu.append(True)
#             yield caso_de_uso
#             self.linhas.append("<navegador fechado>")
#
#         with self.assertLogs(level="INFO"):
#             codigo = comando.executar(configuracoes, chassis, fornecedor, pausar=pausas.append,
#                                       escrever=self.linhas.append)
#         self.abriu = bool(abriu)
#         return codigo
#
#     def test_codigo_de_saida_conta_somente_falhas(self) -> None:
#         esperado = {StatusDaEtapa.SUCESSO: 0, StatusDaEtapa.JA_CONCLUIDO: 0, StatusDaEtapa.FALHA: 1,
#                     StatusDaEtapa.BLOQUEADO: 1, StatusDaEtapa.ERRO: 1}
#         for status, codigo in esperado.items():
#             with self.subTest(status=status):
#                 self.assertEqual(self._executar(_CasoDeUsoFalso(status), _configuracoes(), []), codigo)
#
#     def test_lote_com_chassi_ja_concluido_sai_com_zero(self) -> None:
#         caso_de_uso = _CasoDeUsoFalso(StatusDaEtapa.JA_CONCLUIDO, StatusDaEtapa.SUCESSO)
#         self.assertEqual(self._executar(caso_de_uso, _configuracoes(), [], chassis=(A, B)), 0)
#
#     def test_falha_de_autenticacao_sai_com_um(self) -> None:
#         self.assertEqual(self._executar(_CasoDeUsoFalso(login=StatusDaEtapa.FALHA), _configuracoes(), []), 1)
#
#     def test_requisicao_leva_credenciais_e_chassis_normalizados_em_ordem(self) -> None:
#         caso_de_uso = _CasoDeUsoFalso(StatusDaEtapa.SUCESSO, StatusDaEtapa.SUCESSO)
#         self._executar(caso_de_uso, _configuracoes(), [], chassis=(B.lower(), A))
#         self.assertEqual(caso_de_uso.requisicoes[0].credenciais.usuario, "meu-login")
#         self.assertEqual([c.valor for c in caso_de_uso.requisicoes[0].chassis], [B, A])
#
#     def test_qualquer_chassi_invalido_rejeita_o_lote_antes_de_abrir_o_navegador(self) -> None:
#         caso_de_uso = _CasoDeUsoFalso(StatusDaEtapa.SUCESSO)
#         self.assertEqual(self._executar(caso_de_uso, _configuracoes(headless=False), [], chassis=(A, "123")), 1)
#         self.assertFalse(self.abriu)
#
#     def test_gabarito_completo_nao_pede_nada_no_terminal(self) -> None:
#         for headless in (True, False):
#             with self.subTest(headless=headless):
#                 pausas: list[str] = []
#                 codigo = self._executar(_CasoDeUsoFalso(StatusDaEtapa.SUCESSO, StatusDaEtapa.JA_CONCLUIDO),
#                                         _configuracoes(headless=headless), pausas, chassis=(A, B))
#                 self.assertEqual(codigo, 0)
#                 self.assertEqual(pausas, [])  # nem confirmação, nem ENTER para fechar
#
#     def test_gabarito_incompleto_aciona_o_vendedor_somente_com_navegador_visivel(self) -> None:
#         pausas: list[str] = []
#         sem_janela = _CasoDeUsoFalso(StatusDaEtapa.SUCESSO, gabarito_completo=False)
#         self._executar(sem_janela, _configuracoes(headless=True), pausas)
#         self.assertEqual(sem_janela.vendedores, [None])  # ninguém para responder: o caso de uso não inicia
#         self.assertEqual(pausas, [])
#         self._executar(_CasoDeUsoFalso(StatusDaEtapa.SUCESSO, gabarito_completo=False),
#                        _configuracoes(headless=False), pausas)
#         self.assertEqual(pausas, [comando.PROMPT_RESPOSTA_MANUAL.format(chassi=A)])
#
#     def test_falha_conhecida_ao_abrir_e_informada_sem_lancar_excecao(self) -> None:
#         @contextmanager
#         def fornecedor_quebrado() -> Iterator[_CasoDeUsoFalso]:
#             raise BrasmotoError("navegador não instalado")
#             yield  # pragma: no cover
#
#         with self.assertLogs(level="ERROR") as logs:
#             codigo = comando.executar(_configuracoes(), (A,), fornecedor_quebrado, pausar=lambda _: None)
#         self.assertEqual(codigo, 1)
#         self.assertIn("bot.falhou", "\n".join(logs.output))
#
#
# class VendedorNoTerminalTest(unittest.TestCase):
#     def test_nao_existe_confirmacao_por_sim_no_terminal(self) -> None:
#         self.assertFalse(hasattr(comando.VendedorNoTerminal, "confirmar_respostas"))
#         self.assertFalse(hasattr(comando, "PROMPT_CONFIRMACAO"))
#         self.assertFalse(hasattr(comando, "PROMPT_FECHAR"))
#
#     def test_resposta_manual_espera_o_vendedor(self) -> None:
#         perguntas: list[str] = []
#         comando.VendedorNoTerminal(perguntas.append).responder_manualmente(A)
#         self.assertEqual(perguntas, [comando.PROMPT_RESPOSTA_MANUAL.format(chassi=A)])
#
#
#
# class ExibicaoDoLoteTest(unittest.TestCase):
#     """Exibição no terminal: cada chassi logo que termina e o resumo depois de fechar o navegador."""
#
#     _executar = ComandoMomentoMagicoTest._executar  # o mesmo auxiliar, sem herdar os outros testes
#
#     def test_cada_chassi_aparece_logo_que_termina_e_o_resumo_depois_do_navegador_fechar(self) -> None:
#         C = "9C2JB0100VR031621"
#         codigo = self._executar(_CasoDeUsoFalso(StatusDaEtapa.JA_CONCLUIDO, StatusDaEtapa.SUCESSO, StatusDaEtapa.FALHA),
#                                 _configuracoes(), [], chassis=(A, B, C))
#         self.assertEqual(codigo, 1)  # houve uma falha
#         self.assertEqual(self.linhas, [
#             "LOTE INICIADO", "Total de chassis: 3", "",
#             f"Chassi 1 ({A}): JA_CONCLUIDO", "Etapa: verificacao_da_conclusao", "Mensagem: msg JA_CONCLUIDO", "",
#             f"Chassi 2 ({B}): SUCESSO", "Etapa: verificacao_da_conclusao", "Mensagem: msg SUCESSO", "",
#             f"Chassi 3 ({C}): FALHA", "Etapa: verificacao_da_conclusao", "Mensagem: msg FALHA", "",
#             "<navegador fechado>",
#             "RESUMO DO LOTE", "Total: 3", "SUCESSO: 1", "JA_CONCLUIDO: 1", "FALHA: 1", "BLOQUEADO: 0",
#             "ERRO: 0", "NAO_PROCESSADOS: 0"])
#
#     def test_resumo_mostra_os_nao_processados_depois_de_um_bloqueio(self) -> None:
#         C = "9C2JB0100VR031621"
#         self._executar(_CasoDeUsoFalso(StatusDaEtapa.ERRO, StatusDaEtapa.BLOQUEADO, StatusDaEtapa.SUCESSO),
#                        _configuracoes(), [], chassis=(A, B, C))
#         resumo = self.linhas[self.linhas.index("RESUMO DO LOTE"):]
#         self.assertIn("ERRO: 1", resumo)
#         self.assertIn("BLOQUEADO: 1", resumo)
#         self.assertIn("SUCESSO: 0", resumo)
#         self.assertEqual(resumo[-1], f"NAO_PROCESSADOS: 1 ({C})")
#
#     def test_login_sem_sucesso_aparece_no_resumo(self) -> None:
#         self._executar(_CasoDeUsoFalso(login=StatusDaEtapa.BLOQUEADO), _configuracoes(), [], chassis=(A, B))
#         self.assertIn("Login: BLOQUEADO", self.linhas)
#         self.assertEqual(self.linhas[-1], f"NAO_PROCESSADOS: 2 ({A}, {B})")
#         self.assertFalse(any(linha.startswith("Chassi ") for linha in self.linhas))
#
#     def test_resumo_nao_mostra_credenciais(self) -> None:
#         self._executar(_CasoDeUsoFalso(StatusDaEtapa.SUCESSO), _configuracoes(), [])
#         self.assertFalse(any("super-secreta" in linha or "meu-login" in linha for linha in self.linhas))
#
# if __name__ == "__main__":
#     unittest.main()

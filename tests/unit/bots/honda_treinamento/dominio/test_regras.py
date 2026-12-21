# """Testes das regras que interpretam os textos do portal (dominio/regras.py).
#
# Os textos de login, matrícula e da pergunta 1 são os capturados no portal em 2026-12-15.
# """
# import unittest
#
# from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.gabarito import Gabarito, RespostaValidada
# from brasmoto_bots.bots.honda_treinamento.dominio.regras import (
#     chassi_duplicado_no_curso,
#     chassi_ja_cadastrado_no_curso,
#     chassi_na_pagina,
#     classificar_matricula,
#     encontrar_indicador,
#     encontrar_palavra_de_bloqueio,
#     encontrar_palavra_de_erro,
#     ler_resultado_da_avaliacao,
#     perguntas_na_tela,
#     reproducao_integral,
#     sem_acentos,
# )
#
# INDICADORES = ("Aproveitamento: 100,00%",)
#
#
# class RegrasDoLoginTest(unittest.TestCase):
#     def test_palavra_de_bloqueio_ignora_maiusculas(self) -> None:
#         self.assertEqual(encontrar_palavra_de_bloqueio("Digite o Código de Verificação"),
#                          "código de verificação")
#
#     def test_access_denied_e_bloqueio_de_seguranca(self) -> None:
#         self.assertEqual(encontrar_palavra_de_bloqueio("Access Denied\nYou don't have permission"), "access denied")
#         self.assertEqual(encontrar_palavra_de_bloqueio("Acesso negado"), "acesso negado")
#
#     def test_palavra_de_erro(self) -> None:
#         self.assertEqual(encontrar_palavra_de_erro("Senha inválida, tente novamente"), "senha inválida")
#
#     def test_pagina_limpa_nao_tem_palavras(self) -> None:
#         texto = "Login Senha Entrar Esqueci minha senha"
#         self.assertIsNone(encontrar_palavra_de_bloqueio(texto))
#         self.assertIsNone(encontrar_palavra_de_erro(texto))
#
#
# class RegrasDaMatriculaTest(unittest.TestCase):
#     """Textos capturados do portal em 2026-12-15."""
#
#     CURSO = "Momento Mágico"
#     JA_CADASTRADO = ("Erro ao salvar ficha: Número de chassis já cadastrado no curso\n"
#                      "Curso: Momento Mágico\nTurma: Momento Mágico\nCHASSI\n"
#                      "Insira o número do chassi da motocicleta: *\nCancelar Salvar")
#     CONFIRMADA = ("check_circle_outline\nSua ficha de inscrição foi realizada com sucesso!\n"
#                   "Acesse o curso clicando no botão abaixo\nAcessar curso")
#
#     def test_nova_matricula_e_sucesso(self) -> None:
#         self.assertIs(classificar_matricula(self.CONFIRMADA, self.CURSO)[0], StatusDaEtapa.SUCESSO)
#
#     def test_chassi_ja_cadastrado_no_curso_e_ja_concluido(self) -> None:
#         """Somente quando o portal também mostra que o treinamento foi concluído."""
#         texto = self.JA_CADASTRADO + "\nAproveitamento:\n100,00%"
#         status, mensagem = classificar_matricula(texto, self.CURSO, INDICADORES)
#         self.assertIs(status, StatusDaEtapa.JA_CONCLUIDO)
#         self.assertIn("Número de chassis já cadastrado no curso", mensagem)
#         self.assertFalse(status.representa_falha)
#
#     def test_ja_cadastrado_sem_conclusao_confirmada_e_falha(self) -> None:
#         for indicadores in ((), INDICADORES):  # a mensagem real, sozinha, não prova a conclusão
#             with self.subTest(indicadores=indicadores):
#                 status, mensagem = classificar_matricula(self.JA_CADASTRADO, self.CURSO, indicadores)
#                 self.assertIs(status, StatusDaEtapa.FALHA)
#                 self.assertIn("não confirmou", mensagem)
#
#     def test_progresso_parcial_nao_e_conclusao(self) -> None:
#         texto = self.JA_CADASTRADO + "\nAproveitamento:\n50,00%"
#         self.assertIs(classificar_matricula(texto, self.CURSO, INDICADORES)[0], StatusDaEtapa.FALHA)
#
#     def test_ja_cadastrado_em_outro_curso_nao_e_aceito(self) -> None:
#         texto = (self.JA_CADASTRADO.replace("Curso: Momento Mágico", "Curso: Outro Curso")
#                  + "\nAproveitamento: 100,00%")
#         self.assertIs(classificar_matricula(texto, self.CURSO, INDICADORES)[0], StatusDaEtapa.FALHA)
#
#     def test_outros_erros_de_matricula_sao_falha(self) -> None:
#         for erro in ("Erro ao salvar ficha: Chassi inválido",
#                      "Erro ao salvar ficha: Número de chassis já cadastrado",  # sem "no curso"
#                      "Erro ao salvar ficha: Usuário já cadastrado no curso"):
#             with self.subTest(erro=erro):
#                 texto = f"{erro}\nCurso: Momento Mágico\nCancelar Salvar"
#                 status, mensagem = classificar_matricula(texto, self.CURSO)
#                 self.assertIs(status, StatusDaEtapa.FALHA)
#                 self.assertIn(erro, mensagem)
#                 self.assertTrue(status.representa_falha)
#
#     def test_mensagem_de_ja_cadastrado_fora_de_um_erro_e_ignorada(self) -> None:
#         texto = "Ajuda: número de chassis já cadastrado no curso não pode ser repetido\nCurso: Momento Mágico"
#         self.assertIsNone(classificar_matricula(texto, self.CURSO))
#
#     def test_ficha_antes_de_salvar_nao_e_reconhecida(self) -> None:
#         ficha = "CHASSI\nInsira o número do chassi da motocicleta: *\nCancelar Salvar"
#         self.assertIsNone(classificar_matricula(ficha, self.CURSO))
#
#
# class ChassiJaCadastradoTest(unittest.TestCase):
#     """Cadastrado não é concluído: a regra só reconhece a mensagem no curso esperado."""
#
#     FICHA = "Erro ao salvar ficha: Número de chassis já cadastrado no curso\nCurso: Momento Mágico"
#
#     def test_reconhece_a_mensagem_no_curso_esperado(self) -> None:
#         self.assertTrue(chassi_ja_cadastrado_no_curso(self.FICHA, "Momento Mágico"))
#
#     def test_outro_curso_ou_outra_mensagem_nao_contam(self) -> None:
#         self.assertFalse(chassi_ja_cadastrado_no_curso(self.FICHA, "Pilotagem Segura"))
#         self.assertFalse(chassi_ja_cadastrado_no_curso("Erro ao salvar ficha: Chassi inválido\nCurso: Momento Mágico",
#                                                        "Momento Mágico"))
#
#     def test_cadastrado_sem_indicador_nao_e_concluido(self) -> None:
#         status, _ = classificar_matricula(self.FICHA, "Momento Mágico", ("Aprovado",))
#         self.assertIs(status, StatusDaEtapa.FALHA)
#
#     # Chassi duplicado (tela real analisada em 2026-12-17): mensagem + curso + turma + chassi no campo.
#     FICHA_COMPLETA = ("Erro ao salvar ficha: Número de chassis já cadastrado no curso\nCHASSI\n"
#                       "Curso: Momento Mágico\nTurma: Momento Mágico\nInsira o número do chassi")
#     CHASSI = "9C2KC2250VR201046"
#
#     def test_chassi_duplicado_completo_e_ja_concluido(self) -> None:
#         status, mensagem = classificar_matricula(self.FICHA_COMPLETA, "Momento Mágico", (), self.CHASSI.lower(),
#                                                  self.CHASSI)
#         self.assertIs(status, StatusDaEtapa.JA_CONCLUIDO)
#         self.assertIn("Chassi duplicado", mensagem)
#
#     def test_chassi_duplicado_exige_todos_os_elementos(self) -> None:
#         casos = {
#             "sem turma": (self.FICHA_COMPLETA.replace("Turma: Momento Mágico", ""), self.CHASSI),
#             "outra turma": (self.FICHA_COMPLETA.replace("Turma: Momento Mágico", "Turma: Outra"), self.CHASSI),
#             "campo vazio": (self.FICHA_COMPLETA, ""),
#             "outro chassi no campo": (self.FICHA_COMPLETA, "9C2JC9610VR080192"),
#             "outro curso": (self.FICHA_COMPLETA.replace("Curso: Momento Mágico", "Curso: Outro"), self.CHASSI),
#         }
#         for nome, (texto, no_campo) in casos.items():
#             with self.subTest(nome):
#                 desfecho = classificar_matricula(texto, "Momento Mágico", (), no_campo, self.CHASSI)
#                 self.assertIsNot(desfecho[0], StatusDaEtapa.JA_CONCLUIDO)
#                 self.assertFalse(chassi_duplicado_no_curso(texto, "Momento Mágico", no_campo, self.CHASSI))
#
#     def test_sem_campo_lido_nao_e_chassi_duplicado(self) -> None:
#         self.assertFalse(chassi_duplicado_no_curso(self.FICHA_COMPLETA, "Momento Mágico", None, self.CHASSI))
#
#
# class RegrasDaAvaliacaoTest(unittest.TestCase):
#     """Pergunta 1 como capturada em 2026-12-15 (uma pergunta por tela)."""
#
#     P1 = RespostaValidada("Confirmo que visualizei todo o conteúdo sobre pilotagem com segurança.", "SIM")
#     P2 = RespostaValidada("Outra pergunta validada.", "SIM")
#     TELA_P1 = ("Nome do Aluno:\n\nFulano\n\n1\n\nConfirmo que visualizei todo o conteúdo sobre "
#                "pilotagem com segurança.\n\nAlternativas\n\ta)\t\n\nSIM\n\n\t\tb)\t\n\nNÃO\n"
#                "1  Atual\n2 \nRevisar\nFinalizar Avaliação")
#
#     def test_pergunta_validada_e_encontrada_ignorando_espacos_e_maiusculas(self) -> None:
#         self.assertEqual(perguntas_na_tela(self.TELA_P1, (self.P1, self.P2)), (self.P1,))
#         self.assertEqual(perguntas_na_tela(self.TELA_P1.upper(), (self.P1,)), (self.P1,))
#
#     def test_texto_diferente_nao_e_reconhecido(self) -> None:
#         alterada = self.TELA_P1.replace("todo o conteúdo", "parte do conteúdo")
#         self.assertEqual(perguntas_na_tela(alterada, (self.P1, self.P2)), ())
#
#     def test_gabarito_so_e_completo_com_todas_as_perguntas(self) -> None:
#         self.assertFalse(Gabarito((self.P1,), 2).completo)
#         self.assertTrue(Gabarito((self.P1, self.P2), 2).completo)
#         self.assertFalse(Gabarito((), 0).completo)
#         with self.assertRaises(ValueError):
#             RespostaValidada("  ", "SIM")
#
#     def test_identifica_a_primeira_e_a_segunda_pergunta_reais(self) -> None:
#         p2_real = RespostaValidada("Estou ciente de que a Honda poderá entrar em contato comigo, a fim de "
#                                    "validar a visualização desse conteúdo.", "SIM")
#         gabarito = (self.P1, p2_real)
#         tela_p2 = ("Nome do Aluno:\n\nFulano\n\n2\n\nEstou ciente de que a Honda poderá entrar em contato "
#                    "comigo,\na fim de validar a visualização desse conteúdo.\n\nAlternativas\n\ta)\t\n\nSIM"
#                    "\n\n\t\tb)\t\n\nNÃO\n1\n2  Atual\nRevisar\nFinalizar Avaliação")
#         self.assertEqual(perguntas_na_tela(self.TELA_P1, gabarito), (self.P1,))
#         self.assertEqual(perguntas_na_tela(tela_p2, gabarito), (p2_real,))
#         self.assertTrue(Gabarito(gabarito, 2).completo)
#
#     def test_pergunta_2_com_texto_diferente_nao_e_reconhecida(self) -> None:
#         p2_real = RespostaValidada("Estou ciente de que a Honda poderá entrar em contato comigo, a fim de "
#                                    "validar a visualização desse conteúdo.", "SIM")
#         alterada = "2\nEstou ciente de que a Honda poderá entrar em contato comigo.\nSIM\nNÃO"
#         self.assertEqual(perguntas_na_tela(alterada, (self.P1, p2_real)), ())
#
#     def test_mensagem_de_conclusao_do_portal_e_reconhecida(self) -> None:
#         indicador = ("Você já navegou por todo o conteúdo e atingiu o aproveitamento necessário "
#                      "para aprovação",)
#         tela = ("Você já navegou por todo o conteúdo e atingiu o aproveitamento\nnecessário para aprovação. "
#                 "A partir de agora este curso será mostrado na área de Histórico, junto com os demais "
#                 "cursos concluídos.")
#         self.assertEqual(encontrar_indicador(tela, indicador), indicador[0])
#         janela = "Deseja Avaliar ou Comentar sobre o curso?\n★★★★★\nComentário\nFechar"
#         self.assertIsNone(encontrar_indicador(janela, indicador))  # a janela não é conclusão
#
#     def test_indicador_de_conclusao_ignora_quebras_de_linha_mas_nao_o_valor(self) -> None:
#         self.assertEqual(encontrar_indicador("Aproveitamento:\r\n100,00%", INDICADORES), INDICADORES[0])
#         self.assertIsNone(encontrar_indicador("Aproveitamento:\r\n50,00%", INDICADORES))
#         self.assertIsNone(encontrar_indicador("qualquer coisa", ()))
#
#
# class ReproducaoIntegralTest(unittest.TestCase):
#     """O vídeo só conta como assistido se os trechos reproduzidos cobrirem de 0 até a duração."""
#
#     def test_reproducao_do_inicio_ao_fim_e_integral(self) -> None:
#         self.assertTrue(reproducao_integral(((0.0, 300.0),), 300.0))
#         self.assertTrue(reproducao_integral(((0.0, 150.2), (150.0, 299.6)), 300.0))  # pausa e volta
#
#     def test_comecar_perto_do_fim_nao_e_integral(self) -> None:
#         self.assertFalse(reproducao_integral(((280.0, 300.0),), 300.0))  # player abriu com posição salva
#
#     def test_trecho_pulado_nao_e_integral(self) -> None:
#         self.assertFalse(reproducao_integral(((0.0, 100.0), (200.0, 300.0)), 300.0))
#
#     def test_parar_antes_do_fim_nao_e_integral(self) -> None:
#         self.assertFalse(reproducao_integral(((0.0, 250.0),), 300.0))
#
#     def test_sem_trechos_ou_duracao_invalida_nao_e_integral(self) -> None:
#         for trechos, duracao in (((), 300.0), (((0.0, 300.0),), 0.0), (((0.0, 300.0),), float("nan")),
#                                  (((0.0, 300.0),), float("inf"))):
#             with self.subTest(trechos=trechos, duracao=duracao):
#                 self.assertFalse(reproducao_integral(trechos, duracao))
#
#
# class ResultadoDaAvaliacaoTest(unittest.TestCase):
#     # Texto da tela de resultado do portal real (print de 2026-12-17 16:51), sem o nome do aluno.
#     TELA = ("Anterior\nNome do Aluno:\nVendedor\nPrimeiro acesso:\n17/12/2026 16:50:46\n"
#             "Finalizada em:\n17/12/2026 16:50:57\nNota:\n10\n1\nNota da Questão\n10\n"
#             "Confirmo que visualizei todo o conteúdo sobre pilotagem com segurança.")
#
#     def test_le_finalizada_em_e_nota_da_tela_real(self) -> None:
#         self.assertEqual(ler_resultado_da_avaliacao(self.TELA, "Finalizada em", "Nota"),
#                          ("17/12/2026 16:50:57", "10"))
#
#     def test_rotulo_antigo_nao_reconhece_a_tela_real(self) -> None:
#         """A causa da falha de 2026-12-17: o rótulo configurado era "Data de finalização"."""
#         self.assertIsNone(ler_resultado_da_avaliacao(self.TELA, "Data de finalização", "Nota"))
#
#     def test_historico_nao_e_tela_de_resultado(self) -> None:
#         historico = "Histórico\nCursos Status Conclusão Nota\nMomento Mágico Aprovado 17/12/2026 100"
#         self.assertIsNone(ler_resultado_da_avaliacao(historico, "Finalizada em", "Nota"))
#
#
# class TextosSemAcentoTest(unittest.TestCase):
#     """O portal escreve "video" sem acento; a configuração tem "vídeo"."""
#
#     def test_sem_acentos(self) -> None:
#         self.assertEqual(sem_acentos("Você não assistiu o vídeo"), "Voce nao assistiu o video")
#
#     def test_indicador_sem_acento_so_quando_pedido(self) -> None:
#         texto = "Você não assistiu o video até o final"
#         indicadores = ("Você não assistiu o vídeo até o final",)
#         self.assertIsNone(encontrar_indicador(texto, indicadores))
#         self.assertEqual(encontrar_indicador(texto, indicadores, ignorar_acentos=True), indicadores[0])
#
#
# class ChassiNaPaginaTest(unittest.TestCase):
#     def test_encontra_o_chassi_ignorando_espacos_e_maiusculas(self) -> None:
#         self.assertTrue(chassi_na_pagina("Chassi: 9c2jc9610 vr080192", "9C2JC9610VR080192"))
#
#     def test_outro_chassi_ou_vazio_nao_associa(self) -> None:
#         self.assertFalse(chassi_na_pagina("Chassi: 9C2JC9610VR080193", "9C2JC9610VR080192"))
#         self.assertFalse(chassi_na_pagina("Momento Mágico Progresso: 40%", "9C2JC9610VR080192"))
#         self.assertFalse(chassi_na_pagina("qualquer", ""))
#
#
# class StatusDaEtapaTest(unittest.TestCase):
#     def test_somente_falha_bloqueado_e_erro_contam_como_falha(self) -> None:
#         falhas = {s for s in StatusDaEtapa if s.representa_falha}
#         self.assertEqual(falhas, {StatusDaEtapa.FALHA, StatusDaEtapa.BLOQUEADO, StatusDaEtapa.ERRO})
#
#
# if __name__ == "__main__":
#     unittest.main()

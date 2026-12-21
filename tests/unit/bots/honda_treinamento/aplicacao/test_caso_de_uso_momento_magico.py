# """Testes do CasoDeUsoMomentoMagico com dublês do portal, do curso e do vendedor (sem navegador).
#
# Os dublês registram cada chamada em uma lista (por exemplo "matricular:0192", com os 4 últimos
# dígitos do chassi). Comparar essa lista com a esperada prova a ordem das etapas e o que NÃO foi
# chamado (por exemplo, nenhum envio depois de uma pergunta fora do gabarito).
# """
# import logging
# import unittest
#
# from brasmoto_bots.bots.honda_treinamento.aplicacao.casos_de_uso.caso_de_uso_momento_magico import (
#     CasoDeUsoMomentoMagico,
# )
# from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.requisicoes.requisicao_momento_magico import (
#     RequisicaoMomentoMagico,
# )
# from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.etapa_momento_magico import (
#     EtapaMomentoMagico as Etapa,
# )
# from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
# from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_do_login import StatusDoLogin
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.chassi import Chassi
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.gabarito import Gabarito, RespostaValidada
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_da_etapa import ResultadoDaEtapa
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_do_login import ResultadoDoLogin
# from brasmoto_bots.shared.logging import ExecutionIdFilter
#
# CREDENCIAIS = Credenciais("meu-login", "super-secreta")
# A, B, C, D = (Chassi(v) for v in ("9C2JC9610VR080192", "9C2KC2250VR201046",
#                                   "9C2KC2210TR145207", "9C2KC2200VR503023"))
# OK = ResultadoDaEtapa(StatusDaEtapa.SUCESSO, "ok")
# JA_CONCLUIDO = ResultadoDaEtapa(StatusDaEtapa.JA_CONCLUIDO, "Número de chassis já cadastrado no curso; Aprovado")
# P1 = RespostaValidada("Confirmo que visualizei todo o conteúdo sobre pilotagem com segurança.", "SIM")
# P2 = RespostaValidada("Segunda pergunta validada (texto de teste).", "SIM")
# GABARITO_COMPLETO = Gabarito((P1, P2), quantidade_de_perguntas=2)
# GABARITO_INCOMPLETO = Gabarito((P1,), quantidade_de_perguntas=2)  # situação real: pergunta 2 não capturada
# LOGIN_OK = ResultadoDoLogin(StatusDoLogin.SUCESSO, "entrou")
#
#
# class _PortalFalso:
#     """Dublê do PortalDeTreinamento: registra "login" e devolve o resultado configurado."""
#
#     def __init__(self, chamadas: list[str], resultado: ResultadoDoLogin) -> None:
#         self._chamadas, self._resultado = chamadas, resultado
#
#     def realizar_login(self, credenciais: Credenciais) -> ResultadoDoLogin:
#         """Registra a chamada e devolve o resultado configurado."""
#         self._chamadas.append("login")
#         return self._resultado
#
#
# class _CursoFalso:
#     """Dublê do CursoMomentoMagico.
#
#     desfechos: {(método, últimos 4 dígitos do chassi ou None): resultado ou exceção}. Sem
#     desfecho configurado, a etapa devolve OK.
#     """
#
#     def __init__(self, chamadas: list[str], desfechos: dict) -> None:
#         self._chamadas, self._desfechos = chamadas, desfechos
#         self._atual: str | None = None
#
#     def _registrar(self, nome: str) -> ResultadoDaEtapa:
#         """Registra "nome:chassi" e devolve (ou lança) o desfecho configurado."""
#         self._chamadas.append(f"{nome}:{self._atual}")
#         desfecho = self._desfechos.get((nome, self._atual), OK)
#         if isinstance(desfecho, Exception):
#             raise desfecho
#         return desfecho
#
#     def voltar_ao_inicio(self) -> None:
#         """Registra a volta ao início e lança a exceção configurada, se houver."""
#         self._chamadas.append("voltar_ao_inicio")
#         if isinstance(erro := self._desfechos.get(("voltar_ao_inicio", None)), Exception):
#             raise erro
#
#     def matricular(self, chassi: Chassi) -> ResultadoDaEtapa:
#         self._atual = chassi.valor[-4:]
#         return self._registrar("matricular")
#
#     def assistir_video(self) -> ResultadoDaEtapa:
#         return self._registrar("video")
#
#     def abrir_avaliacao(self) -> ResultadoDaEtapa:
#         return self._registrar("avaliacao")
#
#     def responder_avaliacao(self, gabarito: Gabarito) -> ResultadoDaEtapa:
#         return self._registrar("responder")
#
#     def enviar_avaliacao(self) -> ResultadoDaEtapa:
#         return self._registrar("enviar")
#
#     def verificar_conclusao(self) -> ResultadoDaEtapa:
#         return self._registrar("conclusao")
#
#
# class _VendedorFalso:
#     """Dublê do VendedorPresente: registra cada vez que alguém precisou responder no navegador."""
#
#     def __init__(self, chamadas: list[str]) -> None:
#         self._chamadas = chamadas
#         self.chamados: list[str] = []  # chassis para os quais o vendedor foi acionado
#
#     def responder_manualmente(self, chassi: str) -> None:
#         """Registra que o vendedor respondeu no navegador."""
#         self._chamadas.append(f"manual:{chassi[-4:]}")
#         self.chamados.append(chassi)
#
#
# def _executar(*chassis: Chassi, login: ResultadoDoLogin = LOGIN_OK, desfechos: dict | None = None,
#               id_execucao: str | None = None, gabarito: Gabarito = GABARITO_COMPLETO,
#               com_vendedor: bool = True, acompanhamento=None):
#     """Executa o caso de uso com os dublês. Padrão: gabarito completo e um vendedor disponível
#     (que, com o gabarito completo, nunca deve ser acionado).
#
#     Retorna:
#         (resposta, chamadas registradas, vendedor falso).
#     """
#     chamadas: list[str] = []
#     vendedor = _VendedorFalso(chamadas)
#     caso_de_uso = CasoDeUsoMomentoMagico(_PortalFalso(chamadas, login), _CursoFalso(chamadas, desfechos or {}),
#                                          gabarito)
#     extra = {"id_execucao": id_execucao} if id_execucao else {}
#     requisicao = RequisicaoMomentoMagico(CREDENCIAIS, chassis, **extra)
#     resposta = caso_de_uso.executar(requisicao, vendedor=vendedor if com_vendedor else None,
#                                     acompanhamento=acompanhamento(chamadas) if acompanhamento else None)
#     return resposta, chamadas, vendedor
#
#
# class _AcompanhamentoFalso:
#     """Dublê do AcompanhamentoDoLote: anota os avisos na mesma lista das chamadas ao portal, para
#     conferir que cada resultado chega antes de o próximo chassi começar."""
#
#     def __init__(self, chamadas: list[str]) -> None:
#         self._chamadas = chamadas
#
#     def lote_iniciado(self, total: int) -> None:
#         """Anota o início do lote."""
#         self._chamadas.append(f"lote_iniciado:{total}")
#
#     def chassi_finalizado(self, numero: int, item) -> None:
#         """Anota o resultado do chassi."""
#         self._chamadas.append(f"resultado:{numero}:{item.chassi[-4:]}:{item.status.name}")
#
#
# def _fluxo(final: str) -> list[str]:
#     """Caminho automático: o bot marca pelo gabarito, envia e verifica a conclusão."""
#     return [f"matricular:{final}", f"video:{final}", f"avaliacao:{final}",
#             f"responder:{final}", f"enviar:{final}", f"conclusao:{final}"]
#
#
# def _fluxo_manual(final: str) -> list[str]:
#     """Gabarito incompleto: o vendedor responde e envia no navegador; o bot só verifica a conclusão."""
#     return [f"matricular:{final}", f"video:{final}", f"avaliacao:{final}", f"manual:{final}",
#             f"conclusao:{final}"]
#
#
# TODAS_AS_ETAPAS = (Etapa.MATRICULA, Etapa.VIDEO, Etapa.ABERTURA_DA_AVALIACAO, Etapa.RESPOSTA_DA_AVALIACAO,
#                    Etapa.ENVIO_DA_AVALIACAO, Etapa.VERIFICACAO_DA_CONCLUSAO)
#
#
# class UmChassiTest(unittest.TestCase):
#     def test_executa_as_etapas_em_ordem_e_so_tem_sucesso_apos_verificar_a_conclusao(self) -> None:
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, vendedor = _executar(A)
#         self.assertEqual(chamadas, ["login", *_fluxo("0192")])
#         self.assertTrue(resposta.sucesso)
#         item = resposta.itens[0]
#         self.assertIs(item.status, StatusDaEtapa.SUCESSO)
#         self.assertIs(item.etapa, Etapa.VERIFICACAO_DA_CONCLUSAO)
#         self.assertEqual(item.etapas_concluidas, TODAS_AS_ETAPAS)
#         self.assertEqual(vendedor.chamados, [])  # nenhuma intervenção humana no fluxo normal
#
#     def test_avaliacao_apenas_aberta_nao_e_sucesso(self) -> None:
#         nao_confirmada = ResultadoDaEtapa(StatusDaEtapa.FALHA, "O portal não confirmou a conclusão")
#         with self.assertLogs(level="INFO"):
#             resposta, _, _ = _executar(A, desfechos={("conclusao", "0192"): nao_confirmada})
#         item = resposta.itens[0]
#         self.assertIs(item.status, StatusDaEtapa.FALHA)
#         self.assertIs(item.etapa, Etapa.VERIFICACAO_DA_CONCLUSAO)
#         self.assertIn(Etapa.ABERTURA_DA_AVALIACAO, item.etapas_concluidas)
#         self.assertFalse(resposta.sucesso)
#
#     def test_envio_recusado_e_falha_e_a_conclusao_nao_e_verificada(self) -> None:
#         recusado = ResultadoDaEtapa(StatusDaEtapa.FALHA, "O portal recusou o envio")
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, _ = _executar(A, desfechos={("enviar", "0192"): recusado})
#         self.assertNotIn("conclusao:0192", chamadas)
#         self.assertIs(resposta.itens[0].status, StatusDaEtapa.FALHA)
#         self.assertIs(resposta.itens[0].etapa, Etapa.ENVIO_DA_AVALIACAO)
#
#     def test_tempo_esgotado_apos_o_envio_e_falha(self) -> None:
#         tempo_esgotado = ResultadoDaEtapa(StatusDaEtapa.FALHA, "não confirmou a conclusão em 60s")
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, _ = _executar(A, desfechos={("conclusao", "0192"): tempo_esgotado})
#         self.assertIn("enviar:0192", chamadas)
#         self.assertIs(resposta.itens[0].status, StatusDaEtapa.FALHA)
#         self.assertIn("em 60s", resposta.itens[0].mensagem)
#
#     def test_ja_concluido_nao_repete_nada_e_nao_e_falha(self) -> None:
#         with self.assertLogs(level="INFO") as logs:
#             resposta, chamadas, vendedor = _executar(A, desfechos={("matricular", "0192"): JA_CONCLUIDO})
#         self.assertEqual(chamadas, ["login", "matricular:0192"])  # sem vídeo, sem avaliação
#         self.assertEqual(vendedor.chamados, [])
#         self.assertIs(resposta.itens[0].status, StatusDaEtapa.JA_CONCLUIDO)
#         self.assertEqual(resposta.falhas, 0)
#         self.assertTrue(resposta.sucesso)
#         saida = "\n".join(logs.output)
#         self.assertIn("chassi.finalizado chassi=9C2JC9610VR080192 status=JA_CONCLUIDO", saida)
#         self.assertIn("INFO", next(linha for linha in logs.output if "JA_CONCLUIDO" in linha))
#
#     def test_falha_e_erro_param_o_chassi_e_contam_como_falha(self) -> None:
#         casos = {("matricular", "0192"): ResultadoDaEtapa(StatusDaEtapa.FALHA, "Erro ao salvar ficha: x"),
#                  ("video", "0192"): RuntimeError()}
#         for chave, desfecho in casos.items():
#             with self.subTest(etapa=chave[0]), self.assertLogs(level="INFO"):
#                 resposta, chamadas, _ = _executar(A, desfechos={chave: desfecho})
#                 self.assertTrue(resposta.itens[0].representa_falha)
#                 self.assertEqual(resposta.falhas, 1)
#                 self.assertFalse(resposta.sucesso)
#                 self.assertNotIn("responder:0192", chamadas)
#
#
# class RespostaDaAvaliacaoTest(unittest.TestCase):
#     def test_gabarito_incompleto_nunca_marca_e_o_vendedor_responde(self) -> None:
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, vendedor = _executar(A, gabarito=GABARITO_INCOMPLETO)
#         self.assertEqual(chamadas, ["login", *_fluxo_manual("0192")])
#         self.assertNotIn("responder:0192", chamadas)
#         self.assertEqual(vendedor.chamados, [A.valor])
#         self.assertIs(resposta.itens[0].status, StatusDaEtapa.SUCESSO)  # o portal confirmou
#
#     def test_gabarito_completo_responde_sem_intervencao_humana(self) -> None:
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, vendedor = _executar(A, B)
#         self.assertEqual(chamadas, ["login", *_fluxo("0192"), "voltar_ao_inicio", *_fluxo("1046")])
#         self.assertEqual(vendedor.chamados, [])
#         self.assertTrue(resposta.sucesso)
#
#     def test_gabarito_completo_dispensa_vendedor_presente(self) -> None:
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, _ = _executar(A, com_vendedor=False)
#         self.assertEqual(chamadas, ["login", *_fluxo("0192")])
#         self.assertIs(resposta.itens[0].status, StatusDaEtapa.SUCESSO)
#
#     def test_resposta_manual_sem_conclusao_confirmada_nao_e_sucesso(self) -> None:
#         nao_confirmada = ResultadoDaEtapa(StatusDaEtapa.FALHA, "não confirmada")
#         with self.assertLogs(level="INFO"):
#             resposta, _, _ = _executar(A, gabarito=GABARITO_INCOMPLETO,
#                                        desfechos={("conclusao", "0192"): nao_confirmada})
#         self.assertIs(resposta.itens[0].status, StatusDaEtapa.FALHA)
#
#     def test_pergunta_fora_do_gabarito_bloqueia_sem_enviar(self) -> None:
#         desconhecida = ResultadoDaEtapa(StatusDaEtapa.BLOQUEADO, "A pergunta 2 na tela não corresponde")
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, _ = _executar(A, B, desfechos={("responder", "0192"): desconhecida})
#         self.assertNotIn("enviar:0192", chamadas)
#         self.assertEqual([i.status for i in resposta.itens], [StatusDaEtapa.BLOQUEADO])
#         self.assertEqual(resposta.nao_processados, (B.valor,))
#
#     def test_gabarito_incompleto_sem_vendedor_nada_e_iniciado(self) -> None:
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, _ = _executar(A, B, gabarito=GABARITO_INCOMPLETO, com_vendedor=False)
#         self.assertEqual(chamadas, [])  # nem login, nem matrícula
#         self.assertIs(resposta.login.status, StatusDaEtapa.BLOQUEADO)
#         self.assertEqual(resposta.nao_processados, (A.valor, B.valor))
#         self.assertFalse(resposta.sucesso)
#
#     def test_falha_do_vendedor_e_erro_daquele_chassi(self) -> None:
#         class VendedorQuebrado(_VendedorFalso):
#             def responder_manualmente(self, chassi):
#                 raise EOFError("sem terminal")
#
#         chamadas: list[str] = []
#         caso_de_uso = CasoDeUsoMomentoMagico(_PortalFalso(chamadas, LOGIN_OK), _CursoFalso(chamadas, {}),
#                                              GABARITO_INCOMPLETO)
#         with self.assertLogs(level="INFO"):
#             resposta = caso_de_uso.executar(RequisicaoMomentoMagico(CREDENCIAIS, (A, B)),
#                                             vendedor=VendedorQuebrado(chamadas))
#         self.assertEqual([i.status for i in resposta.itens], [StatusDaEtapa.ERRO, StatusDaEtapa.ERRO])
#         self.assertNotIn("responder:0192", chamadas)
#
#
# class LoteTest(unittest.TestCase):
#     def test_chassi_ja_concluido_nao_interrompe_o_lote(self) -> None:
#         with self.assertLogs(level="INFO") as logs:
#             resposta, chamadas, vendedor = _executar(A, B, C, desfechos={("matricular", "1046"): JA_CONCLUIDO})
#         self.assertEqual(chamadas, ["login", *_fluxo("0192"), "voltar_ao_inicio", "matricular:1046",
#                                     "voltar_ao_inicio", *_fluxo("5207")])
#         self.assertEqual([i.status for i in resposta.itens],
#                          [StatusDaEtapa.SUCESSO, StatusDaEtapa.JA_CONCLUIDO, StatusDaEtapa.SUCESSO])
#         self.assertEqual(vendedor.chamados, [])  # A e C respondidos pelo bot, sem perguntar a ninguém
#         self.assertEqual(resposta.nao_processados, ())
#         self.assertEqual(resposta.falhas, 0)
#         self.assertTrue(resposta.sucesso)
#         self.assertIn("lote.finalizado login=SUCESSO total=3 concluidos=2 ja_concluidos=1 "
#                       "falhas=0 nao_processados=0", "\n".join(logs.output))
#
#     def test_lote_so_com_chassis_ja_concluidos_tem_sucesso(self) -> None:
#         desfechos = {("matricular", c.valor[-4:]): JA_CONCLUIDO for c in (A, B)}
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, _ = _executar(A, B, desfechos=desfechos)
#         self.assertEqual(chamadas, ["login", "matricular:0192", "voltar_ao_inicio", "matricular:1046"])
#         self.assertTrue(resposta.sucesso)
#
#     def test_falha_e_erro_sao_contados_mas_o_lote_continua(self) -> None:
#         desfechos = {("matricular", "0192"): ResultadoDaEtapa(StatusDaEtapa.FALHA, "Erro ao salvar ficha: x"),
#                      ("video", "1046"): RuntimeError("player"),
#                      ("matricular", "5207"): JA_CONCLUIDO}
#         with self.assertLogs(level="INFO"):
#             resposta, _, _ = _executar(A, B, C, D, desfechos=desfechos)
#         self.assertEqual([i.status for i in resposta.itens],
#                          [StatusDaEtapa.FALHA, StatusDaEtapa.ERRO, StatusDaEtapa.JA_CONCLUIDO,
#                           StatusDaEtapa.SUCESSO])
#         self.assertEqual(resposta.falhas, 2)
#         self.assertEqual(resposta.contar(StatusDaEtapa.JA_CONCLUIDO), 1)
#         self.assertFalse(resposta.sucesso)
#
#     def test_cada_chassi_mantem_o_proprio_resultado_e_etapa(self) -> None:
#         desfechos = {("enviar", "0192"): ResultadoDaEtapa(StatusDaEtapa.FALHA, "recusado"),
#                      ("conclusao", "1046"): ResultadoDaEtapa(StatusDaEtapa.FALHA, "não confirmada"),
#                      ("matricular", "5207"): JA_CONCLUIDO}
#         with self.assertLogs(level="INFO"):
#             resposta, _, _ = _executar(A, B, C, D, desfechos=desfechos)
#         self.assertEqual([(i.chassi, i.status, i.etapa) for i in resposta.itens],
#                          [(A.valor, StatusDaEtapa.FALHA, Etapa.ENVIO_DA_AVALIACAO),
#                           (B.valor, StatusDaEtapa.FALHA, Etapa.VERIFICACAO_DA_CONCLUSAO),
#                           (C.valor, StatusDaEtapa.JA_CONCLUIDO, Etapa.MATRICULA),
#                           (D.valor, StatusDaEtapa.SUCESSO, Etapa.VERIFICACAO_DA_CONCLUSAO)])
#         self.assertEqual(resposta.falhas, 2)
#         self.assertEqual(resposta.contar(StatusDaEtapa.SUCESSO), 1)
#
#     def test_bloqueio_do_portal_para_o_lote_e_mantem_o_restante_nao_processado(self) -> None:
#         bloqueado = ResultadoDaEtapa(StatusDaEtapa.BLOQUEADO, "captcha")
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, _ = _executar(A, B, C, desfechos={("matricular", "1046"): bloqueado})
#         self.assertNotIn("matricular:5207", chamadas)
#         self.assertEqual([i.status for i in resposta.itens], [StatusDaEtapa.SUCESSO, StatusDaEtapa.BLOQUEADO])
#         self.assertEqual(resposta.nao_processados, (C.valor,))
#         self.assertFalse(resposta.sucesso)
#
#     def test_falha_de_autenticacao_nao_processa_nenhum_chassi(self) -> None:
#         for status in (StatusDoLogin.FALHA, StatusDoLogin.BLOQUEADO, StatusDoLogin.ERRO):
#             with self.subTest(status=status), self.assertLogs(level="INFO"):
#                 resposta, chamadas, _ = _executar(A, B, login=ResultadoDoLogin(status, "não"))
#                 self.assertEqual(chamadas, ["login"])
#                 self.assertIs(resposta.login.status, StatusDaEtapa[status.name])
#                 self.assertEqual(resposta.itens, ())
#                 self.assertEqual(resposta.nao_processados, (A.valor, B.valor))
#                 self.assertFalse(resposta.sucesso)
#
#     def test_falha_ao_voltar_ao_inicio_interrompe_o_lote(self) -> None:
#         """Sem voltar à página inicial, seguir não é seguro: BLOQUEADO e o resto não é processado."""
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, _ = _executar(A, B, C, desfechos={("voltar_ao_inicio", None): RuntimeError("navegação")})
#         self.assertIs(resposta.itens[0].status, StatusDaEtapa.SUCESSO)
#         self.assertIs(resposta.itens[1].status, StatusDaEtapa.BLOQUEADO)
#         self.assertIn("página inicial", resposta.itens[1].mensagem)
#         self.assertNotIn("matricular:1046", chamadas)  # nada foi feito no chassi seguinte
#         self.assertEqual(resposta.nao_processados, (C.valor,))
#
#     def test_chassi_repetido_e_processado_uma_vez(self) -> None:
#         with self.assertLogs(level="INFO"):
#             resposta, _, _ = _executar(A, A, B)
#         self.assertEqual([i.chassi for i in resposta.itens], [A.valor, B.valor])
#
#     def test_logs_identificados_e_sem_credenciais(self) -> None:
#         with self.assertLogs(level="INFO") as logs:
#             logging.getLogger().handlers[-1].addFilter(ExecutionIdFilter())
#             _executar(A, id_execucao="exec-7")
#         self.assertTrue(all(r.execution_id == "exec-7" for r in logs.records))
#         saida = "\n".join(logs.output)
#         self.assertNotIn("meu-login", saida)
#         self.assertNotIn("super-secreta", saida)
#
#
# class AcompanhamentoDoLoteTest(unittest.TestCase):
#     """Processamento sequencial: cada resultado é avisado assim que sai, antes do próximo chassi."""
#
#     def test_cada_resultado_e_avisado_antes_do_proximo_chassi(self) -> None:
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, _ = _executar(A, B, C, desfechos={("matricular", "1046"): JA_CONCLUIDO},
#                                               acompanhamento=_AcompanhamentoFalso)
#         self.assertEqual(chamadas, [
#             "lote_iniciado:3", "login", *_fluxo("0192"), "resultado:1:0192:SUCESSO",
#             "voltar_ao_inicio", "matricular:1046", "resultado:2:1046:JA_CONCLUIDO",
#             "voltar_ao_inicio", *_fluxo("5207"), "resultado:3:5207:SUCESSO"])
#         self.assertTrue(resposta.sucesso)
#
#     def test_falha_e_erro_nao_interrompem_o_lote(self) -> None:
#         falha = ResultadoDaEtapa(StatusDaEtapa.FALHA, "vídeo não registrado")
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, _ = _executar(
#                 A, B, C, desfechos={("video", "0192"): falha, ("avaliacao", "1046"): RuntimeError("quebrou")},
#                 acompanhamento=_AcompanhamentoFalso)
#         self.assertEqual([i.status for i in resposta.itens],
#                          [StatusDaEtapa.FALHA, StatusDaEtapa.ERRO, StatusDaEtapa.SUCESSO])
#         self.assertEqual([c for c in chamadas if c.startswith("resultado:")],
#                          ["resultado:1:0192:FALHA", "resultado:2:1046:ERRO", "resultado:3:5207:SUCESSO"])
#         self.assertNotIn("avaliacao:0192", chamadas)  # nada depois da falha no mesmo chassi
#         self.assertEqual(resposta.nao_processados, ())
#
#     def test_bloqueio_interrompe_o_lote_e_o_resto_nao_e_tocado(self) -> None:
#         bloqueio = ResultadoDaEtapa(StatusDaEtapa.BLOQUEADO, "Verificação de segurança ('access denied').")
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, _ = _executar(A, B, C, desfechos={("matricular", "1046"): bloqueio},
#                                               acompanhamento=_AcompanhamentoFalso)
#         self.assertEqual(chamadas[-2:], ["matricular:1046", "resultado:2:1046:BLOQUEADO"])
#         self.assertNotIn("matricular:5207", chamadas)
#         self.assertEqual(resposta.nao_processados, (C.valor,))
#         self.assertFalse(resposta.sucesso)
#
#     def test_login_sem_sucesso_nao_avisa_nenhum_chassi(self) -> None:
#         with self.assertLogs(level="INFO"):
#             resposta, chamadas, _ = _executar(A, B, login=ResultadoDoLogin(StatusDoLogin.FALHA, "senha"),
#                                               acompanhamento=_AcompanhamentoFalso)
#         self.assertEqual(chamadas, ["lote_iniciado:2", "login"])
#         self.assertEqual(resposta.nao_processados, (A.valor, B.valor))
#
#     def test_falha_do_acompanhamento_nao_derruba_o_lote(self) -> None:
#         class Quebrado(_AcompanhamentoFalso):
#             def chassi_finalizado(self, numero, item):
#                 raise OSError("terminal fechado")
#
#         with self.assertLogs(level="INFO") as logs:
#             resposta, _, _ = _executar(A, B, acompanhamento=Quebrado)
#         self.assertEqual([i.status for i in resposta.itens], [StatusDaEtapa.SUCESSO, StatusDaEtapa.SUCESSO])
#         self.assertIn("lote.acompanhamento_falhou", "\n".join(logs.output))
#
#
# class RequisicaoTest(unittest.TestCase):
#     def test_lote_vazio_e_rejeitado(self) -> None:
#         with self.assertRaises(ValueError):
#             RequisicaoMomentoMagico(CREDENCIAIS, ())
#
#
# if __name__ == "__main__":
#     unittest.main()

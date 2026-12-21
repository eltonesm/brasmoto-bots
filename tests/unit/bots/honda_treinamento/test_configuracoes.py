# """Testes da leitura de configurações (configuracoes.py) e da montagem em main.py.
#
# Isolamento: cada teste limpa os.environ e aponta ENV_FILE para um arquivo temporário vazio, para
# que o .env real (com as credenciais) nunca seja lido. mock.patch.dict e mock.patch.object
# substituem algo apenas durante o bloco `with` e restauram o original ao sair (como o Mockito,
# mas sem framework extra: unittest.mock vem com o Python).
# """
# import os
# import tempfile
# import unittest
# from pathlib import Path
# from unittest import mock
#
# import yaml
#
# from brasmoto_bots.bots.honda_treinamento.configuracoes import PASTA_RECURSOS, Configuracoes, mesclar_profundamente
# from brasmoto_bots.shared.exceptions import ConfigError
#
# URL_PORTAL = "https://www.honda.com.br/academiadevendas"
# P1 = "Confirmo que visualizei todo o conteúdo sobre pilotagem com segurança."
# P2 = ("Estou ciente de que a Honda poderá entrar em contato comigo, a fim de validar a "
#       "visualização desse conteúdo.")
# MENSAGEM_DE_CONCLUSAO = ("Você já navegou por todo o conteúdo e atingiu o aproveitamento necessário "
#                          "para aprovação")
# CREDENCIAIS = {"HONDA_PORTAL_URL": URL_PORTAL, "HONDA_USERNAME": "meu-login", "HONDA_PASSWORD": "super-secreta"}
#
#
# class _AmbienteIsolado(unittest.TestCase):
#     """Base dos testes que carregam configurações: o .env real nunca é lido."""
#
#     def setUp(self) -> None:
#         self._pasta = tempfile.TemporaryDirectory()
#         self.arquivo_env = Path(self._pasta.name) / "teste.env"
#         self.arquivo_env.write_text("", encoding="utf-8")
#
#     def tearDown(self) -> None:
#         self._pasta.cleanup()
#
#     def ambiente(self, **valores: str) -> mock._patch_dict:
#         """Substitui todas as variáveis de ambiente pelas informadas (dentro de um `with`)."""
#         return mock.patch.dict(os.environ, {"ENV_FILE": str(self.arquivo_env), **valores}, clear=True)
#
#     def carregar(self, **valores: str) -> Configuracoes:
#         """Carrega as configurações com apenas estas variáveis de ambiente."""
#         with self.ambiente(**valores):
#             return Configuracoes.carregar()
#
#
# class ArquivosYamlTest(unittest.TestCase):
#     def test_todos_os_arquivos_sao_mapeamentos(self) -> None:
#         for nome in ("application.yml", "application-dev.yml", "application-prod.yml"):
#             with self.subTest(nome=nome):
#                 dados = yaml.safe_load((PASTA_RECURSOS / nome).read_text(encoding="utf-8"))
#                 self.assertIsInstance(dados, dict)
#
#     def test_sem_credenciais_no_yaml(self) -> None:
#         for caminho in PASTA_RECURSOS.glob("*.yml"):
#             texto = caminho.read_text(encoding="utf-8").lower()
#             with self.subTest(arquivo=caminho.name):
#                 self.assertNotIn("honda_username", texto)
#                 self.assertNotIn("honda_password", texto)
#
#     def test_url_do_portal_fora_do_yaml(self) -> None:
#         for caminho in PASTA_RECURSOS.glob("*.yml"):
#             dados = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
#             with self.subTest(arquivo=caminho.name):
#                 self.assertNotIn("portal", dados)
#                 self.assertNotIn("honda.com.br", caminho.read_text(encoding="utf-8"))
#
#     def test_arquivos_de_configuracao_sao_comentados(self) -> None:
#         for caminho in PASTA_RECURSOS.glob("*.yml"):
#             with self.subTest(arquivo=caminho.name):
#                 self.assertTrue(caminho.read_text(encoding="utf-8").lstrip().startswith("#"))
#
#
# class MesclagemTest(unittest.TestCase):
#     def test_sobrescrita_vence_e_chaves_nao_tocadas_permanecem(self) -> None:
#         base = {"a": {"x": 1, "y": 2}, "b": 1}
#         mesclado = mesclar_profundamente(base, {"a": {"y": 3}, "c": 4})
#         self.assertEqual(mesclado, {"a": {"x": 1, "y": 3}, "b": 1, "c": 4})
#         self.assertEqual(base, {"a": {"x": 1, "y": 2}, "b": 1})  # entrada não foi alterada
#
#
# class CarregamentoTest(_AmbienteIsolado):
#     def test_perfil_dev(self) -> None:
#         c = self.carregar(APP_ENV="dev", **CREDENCIAIS)
#         self.assertEqual(c.ambiente, "dev")
#         self.assertEqual(c.canal_navegador, "chrome")
#         self.assertFalse(c.headless)
#         self.assertEqual((c.tempo_limite_ms, c.atraso_entre_acoes_ms, c.atraso_digitacao_ms), (60000, 600, 350))
#
#     def test_perfil_prod(self) -> None:
#         c = self.carregar(APP_ENV="prod", **CREDENCIAIS)
#         self.assertEqual(c.ambiente, "prod")
#         self.assertEqual(c.canal_navegador, "chromium")
#         self.assertTrue(c.headless)
#         self.assertEqual((c.tempo_limite_ms, c.atraso_entre_acoes_ms, c.atraso_digitacao_ms), (60000, 0, 0))
#
#     def test_configuracoes_comuns_valem_em_todos_os_perfis(self) -> None:
#         for ambiente in ("dev", "prod"):
#             with self.subTest(ambiente=ambiente):
#                 c = self.carregar(APP_ENV=ambiente, **CREDENCIAIS)
#                 self.assertEqual(c.url_portal, URL_PORTAL)
#                 self.assertEqual(c.seletor_usuario, "input[name='login']")
#                 self.assertEqual(c.seletor_senha, "input[name='senha']")
#                 self.assertEqual(c.seletor_entrar, "button[type='submit'][aria-label='Entrar']")
#                 self.assertEqual(c.seletor_cookies, "button[aria-label='Entendi']")
#                 self.assertEqual(c.seletor_sucesso, "")
#
#     def test_ambiente_padrao_e_dev(self) -> None:
#         self.assertEqual(self.carregar(**CREDENCIAIS).ambiente, "dev")
#
#     def test_ambiente_desconhecido_lanca_erro(self) -> None:
#         with self.assertRaises(ConfigError) as ctx:
#             self.carregar(APP_ENV="staging", **CREDENCIAIS)
#         self.assertIn("dev", str(ctx.exception))
#         self.assertIn("prod", str(ctx.exception))
#
#     def test_variaveis_de_ambiente_sobrescrevem_o_yaml_com_conversao_de_tipo(self) -> None:
#         c = self.carregar(APP_ENV="prod", NAVEGADOR_HEADLESS="false", AUTOMACAO_TEMPO_LIMITE_MS="90000",
#                           SELETORES_SUCESSO="a.sair", **CREDENCIAIS)
#         self.assertFalse(c.headless)
#         self.assertEqual(c.tempo_limite_ms, 90000)
#         self.assertEqual(c.seletor_sucesso, "a.sair")
#         self.assertEqual(c.atraso_entre_acoes_ms, 0)  # não sobrescrito: vale o perfil
#
#     def test_valores_do_arquivo_env_sao_usados(self) -> None:
#         self.arquivo_env.write_text(f"APP_ENV=prod\nHONDA_PORTAL_URL={URL_PORTAL}\nHONDA_USERNAME=u\n"
#                                     "HONDA_PASSWORD=p\nAUTOMACAO_ATRASO_ENTRE_ACOES_MS=250\n", encoding="utf-8")
#         c = self.carregar()
#         self.assertEqual(c.ambiente, "prod")
#         self.assertEqual(c.url_portal, URL_PORTAL)
#         self.assertEqual(c.atraso_entre_acoes_ms, 250)
#
#     def test_variavel_real_vence_o_arquivo_env_para_a_url(self) -> None:
#         self.arquivo_env.write_text("HONDA_PORTAL_URL=https://do-dotenv.test\n", encoding="utf-8")
#         c = self.carregar(**{**CREDENCIAIS, "HONDA_PORTAL_URL": "https://da-execucao.test"})
#         self.assertEqual(c.url_portal, "https://da-execucao.test")
#
#     def test_url_ausente_gera_erro_claro_em_todo_ambiente(self) -> None:
#         credenciais = {k: v for k, v in CREDENCIAIS.items() if k != "HONDA_PORTAL_URL"}
#         for ambiente in ("dev", "prod"):
#             for valor in (None, "", "   "):
#                 env = {**credenciais, "APP_ENV": ambiente, **({} if valor is None else {"HONDA_PORTAL_URL": valor})}
#                 with self.subTest(ambiente=ambiente, valor=valor), self.assertRaises(ConfigError) as ctx:
#                     self.carregar(**env)
#                 self.assertIn("HONDA_PORTAL_URL", str(ctx.exception))
#                 self.assertIn(f"APP_ENV={ambiente}", str(ctx.exception))
#
#     def test_url_invalida_lanca_erro(self) -> None:
#         with self.assertRaises(ConfigError) as ctx:
#             self.carregar(**{**CREDENCIAIS, "HONDA_PORTAL_URL": "www.honda.com.br/academiadevendas"})
#         self.assertIn("HONDA_PORTAL_URL", str(ctx.exception))
#
#     def test_sobrescrita_invalida_lanca_erro(self) -> None:
#         for nome, valor in (("AUTOMACAO_TEMPO_LIMITE_MS", "abc"), ("NAVEGADOR_HEADLESS", "talvez")):
#             with self.subTest(nome=nome), self.assertRaises(ConfigError):
#                 self.carregar(**{nome: valor}, **CREDENCIAIS)
#
#     def test_credenciais_ausentes_lancam_erro_de_configuracao(self) -> None:
#         with self.assertRaises(ConfigError) as ctx:
#             self.carregar()
#         self.assertIn("HONDA_PORTAL_URL", str(ctx.exception))
#         self.assertIn("HONDA_USERNAME", str(ctx.exception))
#         self.assertIn("HONDA_PASSWORD", str(ctx.exception))
#
#     def test_credenciais_fora_do_repr(self) -> None:
#         texto = repr(self.carregar(**CREDENCIAIS))
#         self.assertNotIn("super-secreta", texto)
#         self.assertNotIn("meu-login", texto)
#
#
# class ConfiguracoesMomentoMagicoTest(_AmbienteIsolado):
#     def test_lidas_do_yaml_em_todos_os_perfis(self) -> None:
#         for ambiente in ("dev", "prod"):
#             with self.subTest(ambiente=ambiente):
#                 m = self.carregar(APP_ENV=ambiente, **CREDENCIAIS).momento_magico
#                 self.assertEqual(m.texto_curso, "Momento Mágico")
#                 self.assertEqual(m.texto_sem_qr_code, "Preencher sem usar QR Code")
#                 self.assertEqual(m.texto_aviso_tentativa_unica, "apenas uma tentativa")
#                 self.assertEqual(m.velocidade_video, 1.5)
#                 self.assertEqual(m.velocidade_video_segunda_tentativa, 2)
#                 self.assertEqual((m.titulo_janela_nao_concluido, m.texto_nao_janela_nao_concluido,
#                                   m.texto_sim_janela_nao_concluido), ("Atenção", "Não", "Sim"))
#                 self.assertEqual((m.texto_proximo, m.texto_ok_aprovacao, m.texto_meu_historico),
#                                  ("Próximo", "OK", "Meu Histórico"))
#                 self.assertEqual(m.tempo_limite_video_ms, 600_000)
#                 self.assertEqual(m.texto_finalizar_avaliacao, "Finalizar Avaliação")
#                 self.assertEqual(m.respostas, ((P1, "SIM"), (P2, "SIM")))  # textos exatos do portal
#                 self.assertEqual(m.indicadores_de_conclusao, (MENSAGEM_DE_CONCLUSAO,))
#                 self.assertEqual(m.titulo_janela_avaliacao_do_curso, "Deseja Avaliar ou Comentar sobre o curso?")
#                 self.assertEqual(m.seletor_fechar_janela_avaliacao_do_curso,
#                                  'button[aria-label="Fechar a modal"][ng-click="closeModalAvaliarCurso()"]')
#                 self.assertEqual(m.tempo_espera_janela_avaliacao_do_curso_ms, 5000)
#                 self.assertEqual(m.espera_registro_video_ms, 5000)
#                 self.assertEqual(m.indicadores_video_nao_concluido, ("Você não assistiu o vídeo até o final",))
#                 self.assertEqual(m.indicadores_video_concluido, ())  # nenhum validado: sempre reproduz
#                 self.assertEqual(m.indicadores_sequencia_bloqueada, ("Sequência obrigatória não realizada",))
#
#     def test_gabarito_completo_com_as_duas_perguntas(self) -> None:
#         gabarito = self.carregar(**CREDENCIAIS).momento_magico.gabarito
#         self.assertTrue(gabarito.completo)
#         self.assertEqual(gabarito.quantidade_de_perguntas, 2)
#         self.assertEqual([(r.pergunta, r.alternativa) for r in gabarito.respostas], [(P1, "SIM"), (P2, "SIM")])
#
#     def test_indicador_nao_validado_nao_prova_conclusao(self) -> None:
#         indicadores = self.carregar(**CREDENCIAIS).momento_magico.indicadores_de_conclusao
#         self.assertNotIn("Aproveitamento: 100,00%", indicadores)
#
#     def test_padroes_do_codigo_iguais_ao_yaml(self) -> None:
#         """Os testes que criam ConfiguracoesMomentoMagico() direto usam o mesmo que a execução real."""
#         from brasmoto_bots.bots.honda_treinamento.configuracoes import ConfiguracoesMomentoMagico
#         self.assertEqual(self.carregar(**CREDENCIAIS).momento_magico, ConfiguracoesMomentoMagico())
#
#     def test_variavel_de_ambiente_sobrescreve_valor_aninhado(self) -> None:
#         m = self.carregar(MOMENTO_MAGICO_VIDEO_TEMPO_LIMITE_MS="1234", **CREDENCIAIS).momento_magico
#         self.assertEqual(m.tempo_limite_video_ms, 1234)
#
#
# class LogDeInicioTest(_AmbienteIsolado):
#     """Os logs de main() nunca contêm as credenciais (navegador e portal são dublês)."""
#
#     def test_credenciais_nao_aparecem_no_log(self) -> None:
#         from brasmoto_bots.bots.honda_treinamento import main as modulo_main
#         from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_do_login import StatusDoLogin
#         from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
#         from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_do_login import (
#             ResultadoDoLogin,
#         )
#
#         class SessaoFalsa:
#             def __init__(self, configuracoes: Configuracoes) -> None: ...
#             def __enter__(self) -> object: return object()
#             def __exit__(self, *exc: object) -> None: ...
#
#         class PortalFalso:
#             def __init__(self, pagina: object, configuracoes: Configuracoes) -> None: ...
#             def realizar_login(self, credenciais: Credenciais) -> ResultadoDoLogin:
#                 return ResultadoDoLogin(StatusDoLogin.SUCESSO, "Login OK.")
#
#         with self.ambiente(APP_ENV="prod", **CREDENCIAIS), \
#                 mock.patch.object(modulo_main, "SessaoDoNavegador", SessaoFalsa), \
#                 mock.patch.object(modulo_main, "PortalAcademia", PortalFalso), \
#                 self.assertLogs(level="DEBUG") as logs:
#             self.assertEqual(modulo_main.main(), 0)
#         saida = "\n".join(logs.output)
#         self.assertIn("ambiente=prod", saida)
#         self.assertIn("login.finalizado status=SUCESSO", saida)
#         self.assertNotIn("super-secreta", saida)
#         self.assertNotIn("meu-login", saida)
#
#
# class MainMomentoMagicoTest(_AmbienteIsolado):
#     """main(["momento-magico", CHASSI...]) liga o login e as páginas do curso na mesma sessão."""
#
#     def test_comando_executa_o_fluxo_sem_registrar_credenciais(self) -> None:
#         """Gabarito completo: o bot responde, envia e só depois confirma, sem perguntar nada."""
#         perguntas, chamadas, saida, codigo = self._executar_momento_magico("dev")
#         self.assertEqual(codigo, 0)
#         self.assertEqual(perguntas, [])  # nenhuma digitação no terminal, nem para fechar
#         self.assertEqual(chamadas, ["responder", "enviar", "conclusao"])
#         self.assertIn("fluxo=momento_magico", saida)
#         self.assertIn("gabarito_completo=True", saida)
#         self.assertIn("status=JA_CONCLUIDO", saida)
#         self.assertIn("concluidos=1 ja_concluidos=1 falhas=0", saida)
#         self.assertNotIn("super-secreta", saida)
#         self.assertNotIn("meu-login", saida)
#
#     def test_execucao_headless_com_gabarito_completo_e_automatica(self) -> None:
#         perguntas, chamadas, saida, codigo = self._executar_momento_magico("prod")
#         self.assertEqual(codigo, 0)
#         self.assertEqual(perguntas, [])
#         self.assertEqual(chamadas, ["responder", "enviar", "conclusao"])
#         self.assertIn("headless=True", saida)
#
#     def _executar_momento_magico(self, ambiente: str):
#         """Executa main() no perfil informado com dublês; tudo o que for perguntado no terminal é anotado.
#
#         Retorna:
#             (perguntas feitas ao vendedor, chamadas da avaliação, saída do log, código de saída).
#         """
#         from brasmoto_bots.bots.honda_treinamento import main as modulo_main
#         from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
#         from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_do_login import StatusDoLogin
#         from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_da_etapa import (
#             ResultadoDaEtapa,
#         )
#         from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_do_login import (
#             ResultadoDoLogin,
#         )
#
#         pagina = object()
#         paginas: list[object] = []
#         chamadas: list[str] = []
#         ok = ResultadoDaEtapa(StatusDaEtapa.SUCESSO, "ok")
#
#         class SessaoFalsa:
#             def __init__(self, configuracoes: Configuracoes) -> None: ...
#             def __enter__(self) -> object: return pagina
#             def __exit__(self, *exc: object) -> None: ...
#
#         class PortalFalso:
#             def __init__(self, pagina: object, configuracoes: Configuracoes) -> None: paginas.append(pagina)
#             def realizar_login(self, credenciais: object) -> ResultadoDoLogin:
#                 return ResultadoDoLogin(StatusDoLogin.SUCESSO, "Login OK.")
#
#         class CursoFalso:
#             def __init__(self, pagina: object, configuracoes: Configuracoes) -> None: paginas.append(pagina)
#             def voltar_ao_inicio(self) -> None: ...
#             def matricular(self, chassi: object) -> ResultadoDaEtapa:
#                 status = StatusDaEtapa.JA_CONCLUIDO if str(chassi).endswith("1046") else StatusDaEtapa.SUCESSO
#                 return ResultadoDaEtapa(status, "m")
#             def assistir_video(self) -> ResultadoDaEtapa: return ok
#             def abrir_avaliacao(self) -> ResultadoDaEtapa: return ok
#             def responder_avaliacao(self, gabarito: object) -> ResultadoDaEtapa:
#                 chamadas.append("responder")
#                 return ok
#             def enviar_avaliacao(self) -> ResultadoDaEtapa:
#                 chamadas.append("enviar")
#                 return ok
#             def verificar_conclusao(self) -> ResultadoDaEtapa:
#                 chamadas.append("conclusao")
#                 return ResultadoDaEtapa(StatusDaEtapa.SUCESSO, "O portal confirmou a conclusão")
#
#         perguntas: list[str] = []
#
#         def terminal(texto: str) -> str:
#             perguntas.append(texto)
#             return ""
#
#         with self.ambiente(APP_ENV=ambiente, **CREDENCIAIS), \
#                 mock.patch.object(modulo_main, "SessaoDoNavegador", SessaoFalsa), \
#                 mock.patch.object(modulo_main, "PortalAcademia", PortalFalso), \
#                 mock.patch.object(modulo_main, "PaginasMomentoMagico", CursoFalso), \
#                 mock.patch("builtins.input", terminal), \
#                 self.assertLogs(level="DEBUG") as logs:
#             codigo = modulo_main.main(["momento-magico", "9C2KC2250VR201046", "9C2JC9610VR080192"])
#         self.assertEqual(paginas, [pagina, pagina])  # a mesma página autenticada para os dois adaptadores
#         return perguntas, chamadas, "\n".join(logs.output), codigo
#
#     def test_execucao_headless_com_gabarito_incompleto_nao_inicia_nada(self) -> None:
#         from brasmoto_bots.bots.honda_treinamento import main as modulo_main
#
#         class SessaoFalsa:
#             def __init__(self, configuracoes: Configuracoes) -> None: ...
#             def __enter__(self) -> object: return object()
#             def __exit__(self, *exc: object) -> None: ...
#
#         class Intocavel:
#             def __init__(self, pagina: object, configuracoes: Configuracoes) -> None: ...
#             def __getattr__(self, nome: str) -> object:
#                 raise AssertionError(f"{nome} não pode ser chamado sem o vendedor")
#
#         # 3 perguntas esperadas e só 2 validadas: o gabarito fica incompleto
#         with self.ambiente(APP_ENV="prod", MOMENTO_MAGICO_AVALIACAO_QUANTIDADE_DE_PERGUNTAS="3", **CREDENCIAIS), \
#                 mock.patch.object(modulo_main, "SessaoDoNavegador", SessaoFalsa), \
#                 mock.patch.object(modulo_main, "PortalAcademia", Intocavel), \
#                 mock.patch.object(modulo_main, "PaginasMomentoMagico", Intocavel), \
#                 self.assertLogs(level="DEBUG") as logs:
#             self.assertEqual(modulo_main.main(["momento-magico", "9C2JC9610VR080192"]), 1)
#         self.assertIn("lote.nao_iniciado", "\n".join(logs.output))
#
#     def test_falta_de_chassi_e_erro_de_uso(self) -> None:
#         from brasmoto_bots.bots.honda_treinamento import main as modulo_main
#
#         with mock.patch("sys.stderr"), self.assertRaises(SystemExit) as saida:
#             modulo_main.main(["momento-magico"])
#         self.assertEqual(saida.exception.code, 2)
#
#
# if __name__ == "__main__":
#     unittest.main()

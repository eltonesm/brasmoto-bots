# """Garante a direção das dependências entre as camadas lendo os imports de cada módulo.
#
# Por que existe: em Python nada impede um módulo de importar qualquer outro. Este teste faz o
# papel de uma regra do ArchUnit no Java: falha se, por exemplo, o domínio importar o Playwright
# ou a aplicação importar a infraestrutura.
#
# Como funciona: o módulo ast lê o código-fonte como uma árvore sintática (sem executá-lo) e
# coleta os nomes de todos os imports.
# """
# import ast
# import unittest
# from pathlib import Path
#
# import brasmoto_bots.bots.honda_treinamento as bot
#
# BOT = "brasmoto_bots.bots.honda_treinamento"
# PASTA_DO_BOT = Path(bot.__file__).parent
# TECNOLOGIA_EXTERNA = ("playwright", "yaml", "dotenv", "boto3", "fastapi")
#
#
# def _imports(camada: str) -> dict[str, set[str]]:
#     """Módulos importados por cada arquivo .py de uma camada.
#
#     Parâmetros:
#         camada: pasta da camada (por exemplo "dominio").
#
#     Retorna:
#         {arquivo: nomes importados}.
#     """
#     encontrados: dict[str, set[str]] = {}
#     for caminho in (PASTA_DO_BOT / camada).rglob("*.py"):
#         nomes: set[str] = set()
#         for no in ast.walk(ast.parse(caminho.read_text(encoding="utf-8"))):
#             if isinstance(no, ast.Import):
#                 nomes.update(alias.name for alias in no.names)
#             elif isinstance(no, ast.ImportFrom) and no.module:
#                 nomes.add(no.module)
#         encontrados[str(caminho.relative_to(PASTA_DO_BOT))] = nomes
#     return encontrados
#
#
# def _violacoes(camada: str, proibidos: tuple[str, ...]) -> list[str]:
#     """Imports de uma camada que caem em algum dos prefixos proibidos.
#
#     Parâmetros:
#         camada: pasta da camada.
#         proibidos: módulos (ou prefixos de módulos) que a camada não pode importar.
#
#     Retorna:
#         Uma linha "arquivo importa módulo" por violação.
#     """
#     return [f"{arquivo} importa {nome}"
#             for arquivo, nomes in _imports(camada).items()
#             for nome in sorted(nomes)
#             if any(nome == p or nome.startswith(p + ".") for p in proibidos)]
#
#
# class DependenciaEntreCamadasTest(unittest.TestCase):
#     """As dependências apontam para dentro: interfaces -> aplicacao -> dominio."""
#
#     def test_camadas_existem(self) -> None:
#         for camada in ("dominio", "aplicacao", "infraestrutura", "interfaces"):
#             with self.subTest(camada=camada):
#                 self.assertTrue(_imports(camada), f"camada {camada} sem arquivos .py")
#
#     def test_dominio_nao_depende_de_tecnologia_externa_nem_de_camadas_externas(self) -> None:
#         proibidos = TECNOLOGIA_EXTERNA + (f"{BOT}.aplicacao", f"{BOT}.infraestrutura",
#                                           f"{BOT}.interfaces", f"{BOT}.configuracoes", f"{BOT}.main")
#         self.assertEqual(_violacoes("dominio", proibidos), [])
#
#     def test_aplicacao_depende_apenas_do_dominio_e_do_shared(self) -> None:
#         proibidos = TECNOLOGIA_EXTERNA + (f"{BOT}.infraestrutura", f"{BOT}.interfaces",
#                                           f"{BOT}.configuracoes", f"{BOT}.main")
#         self.assertEqual(_violacoes("aplicacao", proibidos), [])
#
#     def test_interfaces_nunca_tocam_a_infraestrutura(self) -> None:
#         proibidos = ("playwright", f"{BOT}.infraestrutura", f"{BOT}.main",
#                      f"{BOT}.aplicacao.casos_de_uso")  # somente as portas de entrada
#         self.assertEqual(_violacoes("interfaces", proibidos), [])
#
#     def test_infraestrutura_nunca_chama_pontos_de_entrada(self) -> None:
#         self.assertEqual(_violacoes("infraestrutura", (f"{BOT}.interfaces", f"{BOT}.main")), [])
#
#
# if __name__ == "__main__":
#     unittest.main()

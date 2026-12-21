# """Testes do objeto de valor Credenciais (ocultas no repr e nunca vazias)."""
# import unittest
#
# from brasmoto_bots.bots.honda_treinamento.dominio.excecoes import CredenciaisInvalidas, ErroDeDominio
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
#
#
# class CredenciaisTest(unittest.TestCase):
#     def test_ocultas_no_repr(self) -> None:
#         texto = repr(Credenciais("meu-login", "super-secreta"))
#         self.assertNotIn("meu-login", texto)
#         self.assertNotIn("super-secreta", texto)
#
#     def test_valores_vazios_sao_rejeitados(self) -> None:
#         for usuario, senha in (("", "p"), ("   ", "p"), ("u", "")):
#             with self.subTest(usuario=usuario, senha=senha), self.assertRaises(CredenciaisInvalidas):
#                 Credenciais(usuario, senha)
#
#     def test_e_um_erro_de_dominio(self) -> None:
#         self.assertTrue(issubclass(CredenciaisInvalidas, ErroDeDominio))
#
#
# if __name__ == "__main__":
#     unittest.main()

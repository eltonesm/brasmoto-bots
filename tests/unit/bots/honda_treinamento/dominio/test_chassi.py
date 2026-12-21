# """Testes do objeto de valor Chassi (validação e normalização do VIN)."""
# import unittest
#
# from brasmoto_bots.bots.honda_treinamento.dominio.excecoes import ChassiInvalido, ErroDeDominio
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.chassi import Chassi
#
#
# class ChassiTest(unittest.TestCase):
#     def test_chassi_valido_e_normalizado(self) -> None:
#         self.assertEqual(Chassi(" 9c2kc2250vr201046 ").valor, "9C2KC2250VR201046")
#         self.assertEqual(str(Chassi("9C2JC9610VR080192")), "9C2JC9610VR080192")
#
#     def test_chassi_invalido_e_rejeitado(self) -> None:
#         for valor in ("", "9C2KC2250VR20104", "9C2KC2250VR2010467", "9C2KC2250VR20104O",
#                       "9C2KC2250VR20104I", "9C2KC2250VR20104Q", "9C2KC2250VR20104-"):
#             with self.subTest(valor=valor), self.assertRaises(ChassiInvalido):
#                 Chassi(valor)
#
#     def test_e_um_erro_de_dominio(self) -> None:
#         self.assertTrue(issubclass(ChassiInvalido, ErroDeDominio))
#
#
# if __name__ == "__main__":
#     unittest.main()

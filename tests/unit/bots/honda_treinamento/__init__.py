"""Testes unitários do bot honda_treinamento: rápidos, sem navegador e sem rede.

Usam o unittest, a biblioteca de testes que já vem com o Python (equivalente ao JUnit):
  - cada classe que herda de unittest.TestCase agrupa testes (como uma classe de teste JUnit);
  - cada método cujo nome começa com `test` é um teste (o prefixo é exigido pelo unittest, como
    o @Test do JUnit);
  - setUp/tearDown equivalem a @BeforeEach/@AfterEach;
  - self.subTest(...) roda o mesmo teste com vários dados (como @ParameterizedTest);
  - self.assertLogs(...) captura os logs para conferir o conteúdo.

Dublês de teste (classes _...Falso) substituem as portas: como os contratos são Protocol, basta
terem os mesmos métodos. Nenhum framework de mock é necessário.

Execução: python -m unittest discover -s tests/unit -t .   (com PYTHONPATH=src)
"""

"""Camada de interfaces: as entradas do programa (linha de comando hoje; HTTP ou fila no futuro).

Responsabilidade: transformar o que a pessoa digitou em uma requisição, chamar o caso de uso
pela porta de entrada e transformar a resposta em código de saída e mensagens no terminal.

Regra de dependência: só chama os casos de uso pelas portas de entrada (aplicacao/contratos/entrada)
e nunca importa a infraestrutura. Em Spring seria a camada de @RestController.
"""

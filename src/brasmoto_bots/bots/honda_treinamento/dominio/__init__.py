"""Camada de domínio: os conceitos e as regras do negócio de treinamento.

Responsabilidade: dizer o que é um chassi válido, o que conta como sucesso, falha ou bloqueio,
e como interpretar os textos que o portal mostra. É a camada mais estável do projeto.

Regra de dependência: o domínio não importa nada das outras camadas nem tecnologia externa
(Playwright, YAML, dotenv). Em Java seria um módulo sem dependência de Spring: regras puras que
podem ser testadas sem navegador (veja tests/unit/bots/honda_treinamento/dominio/).

Quem usa: a aplicação (casos de uso) e a infraestrutura (adaptadores) usam estes tipos para
conversar entre si.
"""

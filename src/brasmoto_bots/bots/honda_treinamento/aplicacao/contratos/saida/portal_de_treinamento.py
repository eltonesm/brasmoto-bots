"""Porta de saída PortalDeTreinamento: entrar no portal com as credenciais do vendedor.

Por que existe: os casos de uso precisam fazer login, mas não devem depender do Playwright. Eles
dependem deste contrato; quem o implementa é infraestrutura/portal/portal_academia.py. Trocar a
tecnologia (ou usar um dublê nos testes) não muda nenhum caso de uso.

Protocol e a comparação com interfaces Java
-------------------------------------------
typing.Protocol define um contrato por "tipagem estrutural": qualquer classe que tenha os
métodos com a mesma assinatura satisfaz o contrato, mesmo sem declarar que o implementa. No
Java a implementação precisa dizer `implements PortalDeTreinamento`; aqui PortalAcademia apenas
tem o método realizar_login, e isso basta (é o "duck typing" com verificação pela IDE/mypy).

Por isso os dublês de teste (classes _PortalFalso nos testes) não herdam nada: basta terem os
mesmos métodos. O `...` no corpo dos métodos indica que eles não têm implementação aqui, como os
métodos abstratos de uma interface.
"""
from __future__ import annotations

from typing import Protocol

from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_do_login import ResultadoDoLogin


class PortalDeTreinamento(Protocol):
    """Contrato do portal de treinamento para o login.

    Comportamento esperado das implementações:
        - Nunca lançar exceção: toda falha vira um ResultadoDoLogin (FALHA, BLOQUEADO ou ERRO).
        - Nunca contornar CAPTCHA ou MFA: ao detectá-los, devolver BLOQUEADO.
        - Nunca registrar as credenciais em logs ou mensagens.
    """

    def realizar_login(self, credenciais: Credenciais) -> ResultadoDoLogin:
        """Abre o portal e entra com as credenciais.

        Parâmetros:
            credenciais: usuário e senha do vendedor.

        Retorna:
            SUCESSO quando o portal deixa a tela de login; FALHA quando recusa as credenciais;
            BLOQUEADO diante de CAPTCHA/MFA; ERRO em falhas técnicas.
        """
        ...

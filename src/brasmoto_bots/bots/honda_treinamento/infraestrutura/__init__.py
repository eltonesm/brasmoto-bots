"""Camada de infraestrutura: adaptadores que implementam os contratos da aplicação.

Responsabilidade: é a única camada que conhece o Playwright, o navegador e o HTML do portal.

    navegador/  abre e fecha o navegador (SessaoDoNavegador)
    portal/     PortalAcademia (implementa PortalDeTreinamento) e PaginasMomentoMagico
                (implementa CursoMomentoMagico)

Na Arquitetura Hexagonal estes são os "adaptadores de saída". Em Spring seriam as classes
anotadas com @Repository ou os clientes HTTP que implementam interfaces da camada de serviço.
Quem os cria e entrega aos casos de uso é main.py.
"""

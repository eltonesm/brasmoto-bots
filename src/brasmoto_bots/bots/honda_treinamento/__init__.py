"""Bot do portal de treinamento de vendas da Honda Motos (Academia de Vendas Honda).

O que o bot faz
---------------
1. Entra no portal com as credenciais do vendedor (fluxo "login").
2. Para cada chassi entregue pelo vendedor, faz o curso "Momento Mágico": matrícula com o
   chassi, vídeo, avaliação e verificação de que o portal registrou a conclusão
   (fluxo "momento-magico").

Mapa do pacote (Clean Architecture + Arquitetura Hexagonal)
-----------------------------------------------------------
    interfaces/      entrada do programa (linha de comando). Chama os casos de uso.
    aplicacao/       casos de uso, contratos (portas) e DTOs. Orquestra o fluxo.
    dominio/         conceitos e regras do negócio. Não conhece Playwright, YAML nem terminal.
    infraestrutura/  adaptadores: implementam os contratos usando Playwright e o navegador.
    configuracoes.py lê o .env e os YAML de recursos/ (como o application.yml do Spring Boot).
    main.py          raiz de composição: cria os adaptadores e os injeta nos casos de uso.

As dependências apontam sempre para dentro: interfaces -> aplicacao -> dominio, e a
infraestrutura implementa os contratos da aplicação. O teste
tests/unit/bots/honda_treinamento/test_arquitetura.py garante essa direção lendo os imports.

Para quem vem do Java
---------------------
- Pacote Python = pasta com __init__.py (este arquivo). Ele é executado no primeiro import do
  pacote e aqui só documenta: não há código.
- Módulo = um arquivo .py. Não existe "uma classe por arquivo" obrigatória como no Java, mas o
  projeto segue essa ideia para facilitar a navegação.
- `from __future__ import annotations`, no topo dos módulos, faz o Python guardar as anotações
  de tipo como texto em vez de avaliá-las ao carregar o módulo. Isso permite citar uma classe
  antes de ela ser definida e deixa a sintaxe `str | None` (equivalente a um tipo que aceita
  null) funcionar em qualquer versão.
- Anotações de tipo (`nome: str`, `-> int`) não são verificadas em tempo de execução como no
  Java: servem para leitura, para a IDE e para ferramentas como mypy. Quem garante as regras são
  os testes e as validações explícitas (por exemplo, em dominio/objetos_de_valor/chassi.py).
- Dependências externas ficam em requirements.in (o que pedimos, como o <dependencies> do Maven)
  e requirements.txt (versões exatas resolvidas pelo pip-tools, como um lockfile).

Onde cada recurso de Python é explicado
---------------------------------------
    dataclass, frozen=True, field(), __post_init__   dominio/objetos_de_valor/chassi.py
    decoradores                                     dominio/objetos_de_valor/chassi.py
    Enum e @property                                 dominio/enumeracoes/status_da_etapa.py
    exceções e hierarquia de erros                   dominio/excecoes/__init__.py
    Protocol (contratos)                             aplicacao/contratos/saida/portal_de_treinamento.py
    ContextVar (id da execução nos logs)             aplicacao/casos_de_uso/caso_de_uso_login.py
    closures e lambda                                aplicacao/casos_de_uso/caso_de_uso_momento_magico.py
    with, __enter__/__exit__, try/except/finally     infraestrutura/navegador/sessao_do_navegador.py
    async/await (e por que não usamos)               infraestrutura/portal/paginas_momento_magico.py
    operador := (walrus)                             infraestrutura/portal/portal_academia.py
    @classmethod e leitura de configuração           configuracoes.py
    @contextmanager, yield e injeção de dependências main.py
"""

"""Camada de aplicação: casos de uso, contratos (portas) e DTOs.

Responsabilidade: orquestrar o fluxo (login uma vez, depois cada chassi etapa por etapa) e
consolidar os resultados. Não sabe COMO o portal é acessado: conversa com ele através de
contratos (portas de saída), que a infraestrutura implementa.

    contratos/entrada/  o que as interfaces chamam (os casos de uso implementam)
    contratos/saida/    o que os casos de uso precisam do mundo externo (a infraestrutura implementa)
    dto/                dados que entram (requisições) e saem (respostas) dos casos de uso
    casos_de_uso/       a lógica de orquestração

Regra de dependência: só importa o domínio e o pacote shared. Em Spring seria a camada de
@Service que depende de interfaces, nunca das implementações (@Repository, clientes HTTP).
"""

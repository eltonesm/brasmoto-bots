"""Enumeração StatusDaEtapa: o desfecho de cada etapa e de cada chassi do Momento Mágico.

Por que existe: o lote precisa distinguir cinco situações com consequências diferentes:

    SUCESSO       o portal confirmou que o treinamento foi concluído        -> próximo chassi
    JA_CONCLUIDO  o portal mostra que este chassi já tinha sido concluído   -> próximo chassi, não é falha
    FALHA         recusa do portal ou conclusão não confirmada (recuperável) -> próximo chassi, é falha
    BLOQUEADO     precisa de uma pessoa (CAPTCHA, pergunta não validada)     -> o lote para
    ERRO          falha técnica inesperada (timeout, elemento ausente)      -> próximo chassi, é falha

Quem usa: as páginas do Momento Mágico classificam cada etapa; o caso de uso decide o avanço do
lote; a interface de linha de comando calcula o código de saída.
"""
from __future__ import annotations

from enum import Enum


# Enum do Python funciona como o enum do Java: um conjunto fixo de instâncias únicas. Cada membro
# tem um nome (StatusDaEtapa.SUCESSO.name == "SUCESSO", usado nos logs) e um valor
# (.value == "sucesso"). Membros são comparados com `is`, porque existe uma única instância de
# cada (como comparar enums com == no Java).
class StatusDaEtapa(Enum):
    """Desfechos possíveis de uma etapa ou de um chassi."""

    SUCESSO = "sucesso"
    JA_CONCLUIDO = "ja_concluido"  # o portal confirma que o treinamento já estava concluído
    FALHA = "falha"                # o portal recusou a etapa ou não confirmou a conclusão
    BLOQUEADO = "bloqueado"        # CAPTCHA/MFA/pergunta não validada: precisa de uma pessoa
    ERRO = "erro"                  # falha técnica (timeout, elemento não encontrado...)

    # @property transforma o método em um atributo calculado: escreve-se status.representa_falha,
    # sem parênteses. É como um getter do Java, mas lido com a sintaxe de campo.
    @property
    def representa_falha(self) -> bool:
        """Se o status conta como falha nos relatórios e no código de saída.

        JA_CONCLUIDO não é falha: o chassi já estava concluído e nada precisou ser repetido.

        Retorna:
            True para FALHA, BLOQUEADO e ERRO.
        """
        return self in (StatusDaEtapa.FALHA, StatusDaEtapa.BLOQUEADO, StatusDaEtapa.ERRO)

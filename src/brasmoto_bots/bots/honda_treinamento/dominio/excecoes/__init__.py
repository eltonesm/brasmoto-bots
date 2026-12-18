"""Exceções do domínio de treinamento.

Em Python, exceções são classes que herdam de Exception (como em Java). Não existe exceção
"checked": nenhuma assinatura declara `throws`, então cada docstring diz quais exceções o método
pode lançar.

A hierarquia permite capturar com a precisão necessária:

    BrasmotoError          (shared) falha esperada e já explicada, de qualquer bot
      ErroDeDominio        regra de negócio deste bot violada
        CredenciaisInvalidas
        ChassiInvalido

A interface de linha de comando captura BrasmotoError para mostrar uma mensagem clara em vez de
um stack trace; qualquer outra exceção é tratada como erro técnico inesperado.
"""
from __future__ import annotations

from brasmoto_bots.shared.exceptions import BrasmotoError


class ErroDeDominio(BrasmotoError):
    """Base das exceções lançadas quando um dado viola uma regra de negócio deste bot."""


class CredenciaisInvalidas(ErroDeDominio):
    """Lançada ao criar Credenciais com usuário vazio ou senha vazia."""


class ChassiInvalido(ErroDeDominio):
    """Lançada ao criar um Chassi que não é um VIN de 17 caracteres válido."""

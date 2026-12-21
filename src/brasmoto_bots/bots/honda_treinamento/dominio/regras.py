from __future__ import annotations

import re
import unicodedata

from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.gabarito import RespostaValidada


PALAVRAS_DE_BLOQUEIO = ("captcha", "recaptcha", "não sou um robô", "verification code",
                        "código de verificação", "autenticação em dois", "two-factor", "mfa",
                        "access denied", "acesso negado")
PALAVRAS_DE_ERRO = ("senha inválida", "usuário inválido", "credenciais inválidas",
                    "invalid password", "invalid username", "incorrect", "login inválido")


def _encontrar(texto: str, palavras: tuple[str, ...]) -> str | None:
    minusculo = texto.lower()
    return next((p for p in palavras if p in minusculo), None)


def encontrar_palavra_de_bloqueio(texto_da_pagina: str) -> str | None:
    return _encontrar(texto_da_pagina, PALAVRAS_DE_BLOQUEIO)


def encontrar_palavra_de_erro(texto_da_pagina: str) -> str | None:
    return _encontrar(texto_da_pagina, PALAVRAS_DE_ERRO)


MENSAGEM_MATRICULA_CONFIRMADA = "ficha de inscrição foi realizada com sucesso"
PREFIXO_ERRO_MATRICULA = "erro ao salvar ficha"
MENSAGEM_CHASSI_JA_CADASTRADO = "número de chassis já cadastrado no curso"


def normalizar(texto: str) -> str:
    return " ".join(texto.split()).casefold()


def sem_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c))


def encontrar_indicador(texto_da_pagina: str, indicadores: tuple[str, ...],
                        ignorar_acentos: bool = False) -> str | None:
    def forma(texto: str) -> str:
        return sem_acentos(normalizar(texto)) if ignorar_acentos else normalizar(texto)

    pagina = forma(texto_da_pagina)
    return next((i for i in indicadores if i.strip() and forma(i) in pagina), None)


def chassi_na_pagina(texto_da_pagina: str, chassi: str) -> bool:
    return bool(chassi) and re.sub(r"\s", "", chassi).upper() in re.sub(r"\s", "", texto_da_pagina).upper()


def chassi_ja_cadastrado_no_curso(texto_da_pagina: str, curso: str) -> bool:
    minusculo = texto_da_pagina.lower()
    return MENSAGEM_CHASSI_JA_CADASTRADO in minusculo and f"curso: {curso.lower()}" in minusculo


def chassi_duplicado_no_curso(texto_da_pagina: str, curso: str, chassi_na_ficha: str | None,
                              chassi: str | None) -> bool:
    if not (chassi_na_ficha and chassi):
        return False
    return (chassi_ja_cadastrado_no_curso(texto_da_pagina, curso)
            and f"turma: {curso.lower()}" in texto_da_pagina.lower()
            and re.sub(r"\s", "", chassi_na_ficha).upper() == re.sub(r"\s", "", chassi).upper())


def classificar_matricula(texto_da_pagina: str, curso: str,
                          indicadores_de_conclusao: tuple[str, ...] = (),
                          chassi_na_ficha: str | None = None,
                          chassi: str | None = None) -> tuple[StatusDaEtapa, str] | None:
    minusculo = texto_da_pagina.lower()
    if MENSAGEM_MATRICULA_CONFIRMADA in minusculo:
        return StatusDaEtapa.SUCESSO, "Matrícula salva."
    linha_de_erro = next((linha.strip() for linha in texto_da_pagina.splitlines()
                          if PREFIXO_ERRO_MATRICULA in linha.lower()), None)
    if linha_de_erro is None:
        return None
    if MENSAGEM_CHASSI_JA_CADASTRADO in linha_de_erro.lower() and chassi_ja_cadastrado_no_curso(texto_da_pagina, curso):
        indicador = encontrar_indicador(texto_da_pagina, indicadores_de_conclusao)
        if indicador:
            return (StatusDaEtapa.JA_CONCLUIDO,
                    f"Chassi já cadastrado em '{curso}' e o portal mostra a conclusão "
                    f"({indicador!r}): {linha_de_erro}")
        if chassi_duplicado_no_curso(texto_da_pagina, curso, chassi_na_ficha, chassi):
            return (StatusDaEtapa.JA_CONCLUIDO,
                    f"Chassi duplicado: {linha_de_erro} (curso e turma '{curso}', chassi {chassi} na "
                    f"ficha). Nada foi salvo de novo.")
        return (StatusDaEtapa.FALHA,
                f"Chassi já cadastrado em '{curso}', mas o portal não confirmou que o treinamento "
                f"foi concluído; verifique no portal: {linha_de_erro}")
    return StatusDaEtapa.FALHA, f"O portal recusou a matrícula: {linha_de_erro}"


def perguntas_na_tela(texto_da_pagina: str,
                      respostas: tuple[RespostaValidada, ...]) -> tuple[RespostaValidada, ...]:
    pagina = normalizar(texto_da_pagina)
    return tuple(r for r in respostas if normalizar(r.pergunta) in pagina)


def ler_resultado_da_avaliacao(texto_da_pagina: str, rotulo_data: str,
                               rotulo_nota: str) -> tuple[str, str] | None:
    def padrao(rotulo: str) -> str:
        return r"\s+".join(map(re.escape, rotulo.split())) + r"\s*:?\s*"

    data = re.search(padrao(rotulo_data) + r"(\d{2}/\d{2}/\d{4}(?:\s*(?:às|-)?\s*\d{2}:\d{2}(?::\d{2})?)?)",
                     texto_da_pagina, re.IGNORECASE)
    nota = re.search(r"(?<!\w)" + padrao(rotulo_nota) + r"(?:obtida\s*:?\s*)?(\d{1,3}(?:[.,]\d{1,2})?)(?![\d/])",
                     texto_da_pagina, re.IGNORECASE)
    if not (data and nota):
        return None
    return " ".join(data.group(1).split()), nota.group(1)


def reproducao_integral(trechos: tuple[tuple[float, float], ...], duracao: float,
                        tolerancia_s: float = 1.0) -> bool:
    if not duracao or duracao != duracao or duracao <= 0 or duracao == float("inf"):
        return False
    coberto_ate = 0.0
    for inicio, fim in sorted(trechos):
        if inicio > coberto_ate + tolerancia_s:
            return False
        coberto_ate = max(coberto_ate, fim)
    return coberto_ate >= duracao - tolerancia_s

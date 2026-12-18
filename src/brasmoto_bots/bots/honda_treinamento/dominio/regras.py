"""Regras de negócio que interpretam os textos mostrados pelo portal.

Por que existe: o portal não oferece uma API; a única forma de saber o que aconteceu é ler a
página. Estas funções recebem o texto da página e decidem o significado dele. Ficam no domínio,
sem Playwright, para poderem ser testadas com textos reais capturados do portal
(tests/unit/bots/honda_treinamento/dominio/test_regras.py).

Quem usa: PortalAcademia (login) e PaginasMomentoMagico (matrícula e avaliação), na
infraestrutura. Elas leem a página com Playwright e entregam o texto a estas regras.
"""
from __future__ import annotations

import re
import unicodedata

from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.gabarito import RespostaValidada

# --- Login ------------------------------------------------------------------------------------

# Palavras que indicam uma verificação ou um bloqueio de segurança. O bot NUNCA tenta contorná-los:
# ao encontrar uma delas, para e devolve BLOQUEADO para que uma pessoa resolva ("Access Denied" é a
# recusa do portal a navegadores automatizados, já vista no modo headless).
PALAVRAS_DE_BLOQUEIO = ("captcha", "recaptcha", "não sou um robô", "verification code",
                        "código de verificação", "autenticação em dois", "two-factor", "mfa",
                        "access denied", "acesso negado")
# Palavras que indicam que o portal recusou as credenciais.
PALAVRAS_DE_ERRO = ("senha inválida", "usuário inválido", "credenciais inválidas",
                    "invalid password", "invalid username", "incorrect", "login inválido")


def _encontrar(texto: str, palavras: tuple[str, ...]) -> str | None:
    """Primeira das palavras presente no texto, sem diferenciar maiúsculas de minúsculas.

    Parâmetros:
        texto: texto da página.
        palavras: palavras procuradas, em minúsculas.

    Retorna:
        A palavra encontrada, ou None se nenhuma aparecer.
    """
    minusculo = texto.lower()
    # next(gerador, padrão) devolve o primeiro item produzido ou o padrão: equivale a
    # stream().filter(...).findFirst().orElse(null) no Java.
    return next((p for p in palavras if p in minusculo), None)


def encontrar_palavra_de_bloqueio(texto_da_pagina: str) -> str | None:
    """Indica se a página pede uma verificação extra (CAPTCHA/MFA).

    Parâmetros:
        texto_da_pagina: texto visível da página.

    Retorna:
        A palavra que denunciou a verificação, ou None.
    """
    return _encontrar(texto_da_pagina, PALAVRAS_DE_BLOQUEIO)


def encontrar_palavra_de_erro(texto_da_pagina: str) -> str | None:
    """Indica se o portal recusou as credenciais.

    Parâmetros:
        texto_da_pagina: texto visível da página depois de enviar o login.

    Retorna:
        A palavra de erro encontrada, ou None.
    """
    return _encontrar(texto_da_pagina, PALAVRAS_DE_ERRO)


# --- Matrícula do Momento Mágico -----------------------------------------------------------------

# Mensagens mostradas pelo portal depois de salvar a ficha de matrícula (capturadas em 2026-12-15).
MENSAGEM_MATRICULA_CONFIRMADA = "ficha de inscrição foi realizada com sucesso"
PREFIXO_ERRO_MATRICULA = "erro ao salvar ficha"
# Mensagem do portal para um chassi que já tem matrícula no curso. Sozinha, ela prova só que a
# matrícula existe e resulta em FALHA. Com "Curso: <curso>", "Turma: <curso>" e o próprio chassi
# no campo da ficha (tela real analisada em 2026-12-17), é a regra de negócio do chassi duplicado:
# JA_CONCLUIDO (veja classificar_matricula).
MENSAGEM_CHASSI_JA_CADASTRADO = "número de chassis já cadastrado no curso"


def normalizar(texto: str) -> str:
    """Forma usada para comparar textos do portal: espaços e quebras de linha viram um espaço, e
    maiúsculas viram minúsculas.

    O portal quebra linhas de formas diferentes (por exemplo "Aproveitamento:\\n100,00%");
    normalizar evita que essa formatação mude o resultado da comparação.

    Parâmetros:
        texto: texto original.

    Retorna:
        O texto normalizado.
    """
    # casefold() é um lower() mais completo para comparações sem diferenciar maiúsculas.
    return " ".join(texto.split()).casefold()


def sem_acentos(texto: str) -> str:
    """O texto sem acentos ("vídeo" -> "video").

    Por que existe: o portal escreve a mesma mensagem com e sem acento (por exemplo "Você não
    assistiu o video até o final", no print de 2026-12-17).

    Parâmetros:
        texto: texto original.

    Retorna:
        O texto com as letras acentuadas trocadas pelas letras sem acento.
    """
    # NFD separa a letra do acento ("í" vira "i" + acento); depois os acentos são descartados.
    return "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c))


def encontrar_indicador(texto_da_pagina: str, indicadores: tuple[str, ...],
                        ignorar_acentos: bool = False) -> str | None:
    """Primeiro indicador (texto configurado) que aparece na página.

    Parâmetros:
        texto_da_pagina: texto visível da página.
        indicadores: textos procurados, como a mensagem de conclusão configurada no YAML.
        ignorar_acentos: compara também sem acentos (usado nas mensagens que o portal escreve dos
            dois jeitos). As perguntas da avaliação nunca usam esta opção.

    Retorna:
        O indicador encontrado, como foi configurado, ou None.
    """
    def forma(texto: str) -> str:
        """Texto normalizado e, se pedido, sem acentos."""
        return sem_acentos(normalizar(texto)) if ignorar_acentos else normalizar(texto)

    pagina = forma(texto_da_pagina)
    return next((i for i in indicadores if i.strip() and forma(i) in pagina), None)


def chassi_na_pagina(texto_da_pagina: str, chassi: str) -> bool:
    """Indica se o número do chassi aparece no texto (sem diferenciar maiúsculas e espaços).

    Usado para associar uma matrícula em andamento ao chassi atual: sem o número do chassi na
    tela, "Continuar estudando" pode ser a matrícula de outro chassi.

    Parâmetros:
        texto_da_pagina: texto visível (o card do curso ou a página do curso).
        chassi: o chassi em processamento.

    Retorna:
        True se os 17 caracteres do chassi aparecerem juntos no texto.
    """
    return bool(chassi) and re.sub(r"\s", "", chassi).upper() in re.sub(r"\s", "", texto_da_pagina).upper()


def chassi_ja_cadastrado_no_curso(texto_da_pagina: str, curso: str) -> bool:
    """Indica se a ficha mostra "Número de chassis já cadastrado no curso" para o curso esperado.

    Isso prova que a matrícula existe, não que o treinamento foi concluído.

    Parâmetros:
        texto_da_pagina: texto visível da página depois de salvar a ficha.
        curso: nome do curso esperado (a ficha mostra "Curso: <nome>").

    Retorna:
        True se a mensagem e o curso esperado estiverem na página.
    """
    minusculo = texto_da_pagina.lower()
    return MENSAGEM_CHASSI_JA_CADASTRADO in minusculo and f"curso: {curso.lower()}" in minusculo


def chassi_duplicado_no_curso(texto_da_pagina: str, curso: str, chassi_na_ficha: str | None,
                              chassi: str | None) -> bool:
    """Indica o cenário do chassi duplicado: a regra de negócio que vale como JA_CONCLUIDO.

    Exige, juntos: a mensagem "Número de chassis já cadastrado no curso", "Curso: <curso>",
    "Turma: <curso>" e o próprio chassi preenchido no campo CHASSI da ficha.

    Parâmetros:
        texto_da_pagina: texto visível da ficha depois de salvar.
        curso: nome do curso (e da turma) esperado, "Momento Mágico".
        chassi_na_ficha: o valor do campo CHASSI da ficha (None se não foi lido).
        chassi: o chassi em processamento (None se não informado).

    Retorna:
        True somente com todos os elementos na tela.
    """
    if not (chassi_na_ficha and chassi):
        return False
    return (chassi_ja_cadastrado_no_curso(texto_da_pagina, curso)
            and f"turma: {curso.lower()}" in texto_da_pagina.lower()
            and re.sub(r"\s", "", chassi_na_ficha).upper() == re.sub(r"\s", "", chassi).upper())


def classificar_matricula(texto_da_pagina: str, curso: str,
                          indicadores_de_conclusao: tuple[str, ...] = (),
                          chassi_na_ficha: str | None = None,
                          chassi: str | None = None) -> tuple[StatusDaEtapa, str] | None:
    """Classifica a página mostrada depois de salvar a ficha de matrícula do curso.

    Regra de negócio:
        SUCESSO       o portal confirmou a nova matrícula.
        JA_CONCLUIDO  o chassi já está cadastrado neste curso E (a página mostra um indicador de
                      conclusão OU é o cenário do chassi duplicado: curso e turma esperados e o
                      próprio chassi no campo da ficha, veja chassi_duplicado_no_curso).
        FALHA         já cadastrado sem nenhuma dessas confirmações, já cadastrado em outro
                      curso, ou qualquer outro erro de matrícula.
        None          nada reconhecível na tela (quem chamou decide o que fazer).

    Parâmetros:
        texto_da_pagina: texto visível da página.
        curso: nome do curso esperado (a ficha mostra "Curso: <nome>" e "Turma: <nome>").
        indicadores_de_conclusao: textos que provam a conclusão do treinamento.
        chassi_na_ficha: o valor do campo CHASSI depois de salvar (opcional).
        chassi: o chassi em processamento (opcional).

    Retorna:
        Uma tupla (status, mensagem) ou None. Em Python, uma função pode devolver vários valores
        em uma tupla, e quem chama pode desempacotá-los: `status, mensagem = classificar_...`.
    """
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


# --- Avaliação ---------------------------------------------------------------------------------

def perguntas_na_tela(texto_da_pagina: str,
                      respostas: tuple[RespostaValidada, ...]) -> tuple[RespostaValidada, ...]:
    """Respostas validadas cuja pergunta aparece na página.

    A comparação é feita com o texto completo da pergunta (após normalizar), sem semelhança
    aproximada: se o portal mudar uma palavra, a pergunta deixa de ser reconhecida e o bot para,
    em vez de arriscar uma resposta.

    Parâmetros:
        texto_da_pagina: texto visível da página da avaliação.
        respostas: respostas do gabarito.

    Retorna:
        As respostas cuja pergunta está na tela (vazio se nenhuma estiver).
    """
    pagina = normalizar(texto_da_pagina)
    return tuple(r for r in respostas if normalizar(r.pergunta) in pagina)


def ler_resultado_da_avaliacao(texto_da_pagina: str, rotulo_data: str,
                               rotulo_nota: str) -> tuple[str, str] | None:
    """Data de finalização e nota da tela de resultado da avaliação, se as duas estiverem na tela.

    O que isso prova: que o portal registrou o envio da avaliação e atribuiu uma nota. Não prova
    a conclusão do curso (aprovação e demais itens obrigatórios), que continua dependendo do
    indicador de conclusão na página do curso.

    Parâmetros:
        texto_da_pagina: texto visível da página.
        rotulo_data: rótulo da data (por exemplo "Data de finalização"), seguido de dd/mm/aaaa e,
            opcionalmente, do horário.
        rotulo_nota: rótulo da nota (por exemplo "Nota"), seguido do número.

    Retorna:
        (data, nota) como aparecem na tela; None se faltar qualquer uma das duas.
    """
    def padrao(rotulo: str) -> str:
        """Rótulo com qualquer espaçamento, seguido de ":" opcional."""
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
    """Indica se os trechos reproduzidos nesta sessão cobrem o vídeo inteiro, do início ao fim.

    Regra de negócio: o treinamento exige assistir ao vídeo inteiro. O player dizer que está no
    fim (ended) não basta, porque ele pode ter aberto no fim ou perto dele, ou pulado trechos. Esta
    regra olha o que foi de fato reproduzido (a lista "played" do player HTML5) e exige que os
    trechos, juntos, vão de 0 até a duração, sem buracos maiores que a tolerância.

    Parâmetros:
        trechos: pares (início, fim), em segundos, dos trechos reproduzidos.
        duracao: duração do vídeo, em segundos.
        tolerancia_s: folga para arredondamentos do player no início, no fim e entre trechos.

    Retorna:
        True somente se a cobertura for integral; False com duração desconhecida ou inválida.
    """
    if not duracao or duracao != duracao or duracao <= 0 or duracao == float("inf"):  # NaN != NaN
        return False
    coberto_ate = 0.0
    for inicio, fim in sorted(trechos):
        if inicio > coberto_ate + tolerancia_s:
            return False  # buraco: um trecho não foi reproduzido
        coberto_ate = max(coberto_ate, fim)
    return coberto_ate >= duracao - tolerancia_s

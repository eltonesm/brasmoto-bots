from __future__ import annotations

import logging
import os
import re
import time
import unicodedata
from collections.abc import Callable

from playwright.sync_api import Dialog, Frame, Locator, Page, TimeoutError as PlaywrightTimeout

from brasmoto_bots.bots.momento_magico.configuracoes import Configuracoes
from brasmoto_bots.bots.momento_magico.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
from brasmoto_bots.bots.momento_magico.dominio.objetos_de_valor.gabarito import Gabarito, RespostaValidada
from brasmoto_bots.bots.momento_magico.dominio.objetos_de_valor.resultado_da_etapa import ResultadoDaEtapa
from brasmoto_bots.bots.momento_magico.infraestrutura.portal.portal_academia import encontrar_palavra_de_bloqueio
from brasmoto_bots.shared.exceptions import first_line
from brasmoto_bots.shared.logging import get_logger, log_event

_log = get_logger(__name__)

_PASTA_PRINTS = "screenshots"
_INTERVALO_VIDEO_MS = 2_000
_INTERVALO_CONCLUSAO_MS = 500
_ESPERA_OK_APROVACAO_MS = 5_000

_JS_DESFECHO_MATRICULA = """(palavras) => {
    const texto = (document.body.innerText || '').toLowerCase();
    return palavras.some(p => texto.includes(p));
}"""
_JS_TOCAR = """async (v, velocidade) => {
    v.playbackRate = velocidade;
    try { await v.play(); } catch (e) { return 'erro ao tocar: ' + e.message; }
    return {t: v.currentTime, d: v.duration, rate: v.playbackRate, paused: v.paused};
}"""
_TOLERANCIA_POSICAO_S = 1.0
_ESPERA_RESPOSTA_AO_FECHAR_MS = 5_000
_JS_ESTADO_DO_VIDEO = """v => ({
    t: v.currentTime, d: v.duration, terminou: v.ended, rate: v.playbackRate,
    trechos: Array.from({length: v.played.length}, (_, i) => [v.played.start(i), v.played.end(i)])
})"""
_JS_VOLTAR_AO_INICIO = """async v => {
    v.pause();
    await new Promise(pronto => {
        const fim = setTimeout(pronto, 5000);
        v.addEventListener('seeked', () => { clearTimeout(fim); pronto(); }, {once: true});
        v.currentTime = 0;
    });
    return v.currentTime;
}"""
_JS_TERMINOU_NA_VELOCIDADE = """([v, velocidade]) => {
    if (!v.ended && v.playbackRate !== velocidade) {
        v.playbackRate = velocidade;
        v.dataset.botVelocidadeReposta = String(Number(v.dataset.botVelocidadeReposta || 0) + 1);
    }
    return v.ended;
}"""
_JS_VELOCIDADE_REPOSTA = "v => Number(v.dataset.botVelocidadeReposta || 0)"
_JS_ALGUM_TEXTO = """(textos) => {
    const pagina = (document.body.innerText || '').replace(/\\s+/g, ' ').toLowerCase();
    return textos.some(t => t && pagina.includes(t.replace(/\\s+/g, ' ').toLowerCase()));
}"""
_JS_SITUACAO_INICIAL = """([secao, curso, botao, naoMatriculado]) => {
    const norm = s => (s || '').replace(/\\s+/g, ' ').trim().toLowerCase();
    const todos = [...document.querySelectorAll('body *')];
    const ehTitulo = e => norm(e.textContent) === norm(secao);
    const ehBotao = e => ['BUTTON', 'A'].includes(e.tagName) || e.getAttribute('role') === 'button';
    const botoes = todos.filter(e => ehBotao(e) && norm(e.textContent) === norm(botao));
    for (const b of botoes) {
        let card = b.parentElement;
        while (card && card !== document.body
               && ![...card.querySelectorAll('*')].some(e => norm(e.textContent) === norm(curso))) {
            card = card.parentElement;
        }
        if (!card || card === document.body) continue;
        if ([...card.querySelectorAll('*')].some(ehTitulo)) continue;
        if (botoes.filter(x => card.contains(x)).length !== 1) continue;
        let secaoDoCard = card.parentElement;
        while (secaoDoCard && ![...secaoDoCard.querySelectorAll('*')].some(ehTitulo)) {
            secaoDoCard = secaoDoCard.parentElement;
        }
        if (!secaoDoCard) continue;
        document.querySelectorAll('[data-bot-continuar]').forEach(x => x.removeAttribute('data-bot-continuar'));
        b.setAttribute('data-bot-continuar', '1');
        return 'em_andamento';
    }
    if (norm(document.body.innerText).includes(norm(naoMatriculado))) return 'nao_matriculado';
    return null;
}"""
_JS_CURSO_ABERTO = """(textos) => {
    if (document.querySelector('video')) return true;
    const pagina = (document.body.innerText || '').replace(/\\s+/g, ' ').toLowerCase();
    return textos.some(t => t && pagina.includes(t.replace(/\\s+/g, ' ').toLowerCase()));
}"""
_JS_MARCAR_X_DO_RESULTADO = """([rotuloData, rotuloNota, seletor]) => {
    const norm = s => (s || '').replace(/\\s+/g, ' ').toLowerCase();
    const visivel = e => { const r = e.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; };
    document.querySelectorAll('[data-bot-fechar-resultado]').forEach(e => e.removeAttribute('data-bot-fechar-resultado'));
    const d = norm(rotuloData), n = norm(rotuloNota);
    const comOsDois = [...document.body.querySelectorAll('*')]
        .filter(e => { const t = norm(e.innerText); return t.includes(d) && t.includes(n) && visivel(e); });
    const base = comOsDois.find(e => !comOsDois.some(o => o !== e && e.contains(o)));
    if (!base) return {erro: 'a tela de resultado não foi localizada'};
    for (let bloco = base; bloco && bloco !== document.documentElement; bloco = bloco.parentElement) {
        const xs = [...bloco.querySelectorAll(seletor)].filter(visivel);
        if (!xs.length) continue;
        if (xs.length > 1) return {erro: xs.length + ' botões X visíveis no bloco do resultado'};
        const rx = xs[0].getBoundingClientRect(), rb = bloco.getBoundingClientRect();
        if (rx.left < rb.left + rb.width / 2 || rx.top > rb.top + rb.height / 2)
            return {erro: 'o único X do bloco do resultado não está no canto superior direito'};
        xs[0].setAttribute('data-bot-fechar-resultado', '1');
        return {ok: true};
    }
    return {erro: 'nenhum X visível ao redor da tela de resultado'};
}"""
_JS_RESULTADO_FECHADO = """(rotuloData) => {
    const n = s => (s || '').replace(/\\s+/g, ' ').toLowerCase();
    return !n(document.body.innerText).includes(n(rotuloData));
}"""
_JS_LOCALIZAR_JANELA_DO_AVISO = r"""([textoAviso, rotuloBotao]) => {
    const limpar = s => (s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '')
        .replace(/\s+/g, ' ').trim().toLowerCase();
    const visivel = e => {
        const r = e.getBoundingClientRect();
        const estilo = getComputedStyle(e);
        return r.width > 0 && r.height > 0 && estilo.visibility !== 'hidden'
            && estilo.display !== 'none';
    };
    document.querySelectorAll('[data-bot-janela-aviso]').forEach(e =>
        e.removeAttribute('data-bot-janela-aviso'));
    const aviso = limpar(textoAviso);
    const botao = limpar(rotuloBotao);
    const candidatos = [...document.body.querySelectorAll('div, section, form, dialog, [role=dialog]')]
        .filter(e => visivel(e) && limpar(e.innerText).includes(aviso)
            && [...e.querySelectorAll('button, a, [role=button], input[type=button]')]
                .some(b => visivel(b) && limpar(b.innerText || b.value) === botao));
    const menores = candidatos.filter(e =>
        !candidatos.some(outro => outro !== e && e.contains(outro)));
    if (menores.length !== 1) return {quantidade: menores.length};
    menores[0].setAttribute('data-bot-janela-aviso', '1');
    return {quantidade: 1};
}"""

_JS_MARCAR_BOTAO_NA_JANELA = """([textos, rotulo, outros]) => {
    const limpar = s => (s || '').normalize('NFD').replace(/[\\u0300-\\u036f]/g, '')
        .replace(/\\s+/g, ' ').trim().toLowerCase();
    const visivel = e => { const r = e.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; };
    document.querySelectorAll('[data-bot-alvo]').forEach(e => e.removeAttribute('data-bot-alvo'));
    const procurados = textos.map(limpar);
    const botoes = (el, r) => [...el.querySelectorAll('button, a, [role=button], input[type=button]')]
        .filter(b => visivel(b) && limpar(b.innerText || b.value) === limpar(r));
    const candidatos = [...document.body.querySelectorAll('*')].filter(e => visivel(e)
        && procurados.every(t => limpar(e.innerText).includes(t))
        && botoes(e, rotulo).length && outros.every(o => botoes(e, o).length));
    const janela = candidatos.find(e => !candidatos.some(o => o !== e && e.contains(o)));
    if (!janela) return null;
    const alvos = botoes(janela, rotulo);
    if (alvos.length !== 1) return {erro: alvos.length + ' botões ' + rotulo + ' na janela'};
    alvos[0].setAttribute('data-bot-alvo', '1');
    return {texto: (janela.innerText || '').replace(/\\s+/g, ' ').trim()};
}"""
_JS_ALGUM_TEXTO_SEM_ACENTO = """(textos) => {
    const limpar = s => (s || '').normalize('NFD').replace(/[\\u0300-\\u036f]/g, '')
        .replace(/\\s+/g, ' ').toLowerCase();
    const pagina = limpar(document.body.innerText);
    return textos.some(t => t && pagina.includes(limpar(t)));
}"""
_JS_HTML_DA_JANELA = """(seletor) => {
    const b = document.querySelector(seletor);
    if (!b) return '(botão não encontrado neste frame)';
    const janela = b.closest('.modal, [role=dialog], .modal-dialog, .modal-content')
        || (b.parentElement && b.parentElement.parentElement) || b;
    return janela.outerHTML.slice(0, 5000);
}"""
_SESSAO_PERDIDA = ("A sessão autenticada foi perdida: o portal mostra a tela de login. O lote é "
                   "interrompido; nenhuma ação que dependa da sessão é tentada.")
_JS_TEXTO_DO_CARD = """(botao, curso) => {
    for (let n = botao; n && n !== document.body; n = n.parentElement)
        if ((n.innerText || '').includes(curso)) return n.innerText;
    return '';
}"""
_JS_LOCALIZAR_ALTERNATIVA = """([pergunta, alternativa]) => {
    const limpar = s => (s || '').normalize('NFD').replace(/[\\u0300-\\u036f]/g, '')
        .replace(/\\s+/g, ' ').trim().toLowerCase();
    const visivel = e => {
        const r = e.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden';
    };
    document.querySelectorAll('[data-bot-resposta]').forEach(e => e.removeAttribute('data-bot-resposta'));
    const q = limpar(pergunta);
    const a = limpar(alternativa);
    const limparAlternativa = texto => limpar(texto).replace(/^[a-z]\\s*[).:-]\\s*/, '');
    const perguntas = [...document.body.querySelectorAll('*')]
        .filter(e => visivel(e) && limpar(e.innerText) === q
            && ![...e.children].some(c => limpar(c.innerText) === q));
    if (perguntas.length !== 1) return {erro: perguntas.length + ' elementos visíveis correspondem à pergunta'};
    for (let bloco = perguntas[0]; bloco && bloco !== document.body; bloco = bloco.parentElement) {
        const rotulos = [...bloco.querySelectorAll('label, [role=radio], [role=checkbox]')]
            .filter(e => visivel(e)
                && limparAlternativa(e.innerText || e.getAttribute('aria-label')) === a);
        if (rotulos.length !== 1) continue;
        const rotulo = rotulos[0];
        let entrada = rotulo.matches('input') ? rotulo : rotulo.querySelector('input[type=radio], input[type=checkbox]');
        if (!entrada && rotulo.htmlFor) entrada = document.getElementById(rotulo.htmlFor);
        if (!entrada && rotulo.getAttribute('role')) {
            rotulo.setAttribute('data-bot-resposta', '1');
            return {ok: true, selecionada: rotulo.getAttribute('aria-checked') === 'true'};
        }
        if (!entrada || !bloco.contains(entrada)) continue;
        rotulo.setAttribute('data-bot-resposta', '1');
        entrada.setAttribute('data-bot-entrada', '1');
        return {ok: true, selecionada: entrada.checked};
    }
    return null;
}"""

_JS_LOCALIZAR_BOTAO_PROXIMA_PERGUNTA = r"""() => {
    const limpar = s => (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
    const visivel = e => {
        const r = e.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden';
    };
    document.querySelectorAll('[data-bot-proxima-pergunta]').forEach(e =>
        e.removeAttribute('data-bot-proxima-pergunta'));
    const revisar = [...document.querySelectorAll('button, a, [role=button]')]
        .filter(e => visivel(e) && limpar(e.innerText || e.getAttribute('aria-label')) === 'revisar');
    if (revisar.length !== 1) return {erro: revisar.length + ' controles Revisar visíveis'};
    for (let bloco = revisar[0].parentElement; bloco && bloco !== document.body; bloco = bloco.parentElement) {
        const controles = [...bloco.querySelectorAll('button, a, [role=button]')].filter(visivel);
        if (controles.length === 2 && controles.includes(revisar[0])) {
            const proximo = controles.find(e => e !== revisar[0]);
            proximo.setAttribute('data-bot-proxima-pergunta', '1');
            return {ok: true};
        }
    }
    return {erro: 'controle de avanço ao lado de Revisar não identificado de forma única'};
}"""
_JS_RESPOSTA_SELECIONADA = """() => {
    const alvo = document.querySelector('[data-bot-resposta]');
    if (!alvo) return null;
    if (alvo.matches('input[type=radio], input[type=checkbox]')) return alvo.checked;
    const entrada = alvo.querySelector('input[type=radio], input[type=checkbox]')
        || (alvo.htmlFor ? document.getElementById(alvo.htmlFor) : null);
    if (entrada) return entrada.checked;
    if (alvo.getAttribute('role')) return alvo.getAttribute('aria-checked') === 'true';
    return null;
}"""



def _normalizar(texto: str) -> str:
    return " ".join(texto.split()).casefold()


def _sem_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c))


def _encontrar_indicador(texto_da_pagina: str, indicadores: tuple[str, ...],
                         ignorar_acentos: bool = False) -> str | None:
    def forma(texto: str) -> str:
        return _sem_acentos(_normalizar(texto)) if ignorar_acentos else _normalizar(texto)

    pagina = forma(texto_da_pagina)
    return next((i for i in indicadores if i.strip() and forma(i) in pagina), None)


_MENSAGEM_MATRICULA_CONFIRMADA = "ficha de inscrição foi realizada com sucesso"
_PREFIXO_ERRO_MATRICULA = "erro ao salvar ficha"
_MENSAGEM_CHASSI_JA_CADASTRADO = "número de chassis já cadastrado no curso"


def _chassi_na_pagina(texto_da_pagina: str, chassi: str) -> bool:
    return bool(chassi) and re.sub(r"\s", "", chassi).upper() in re.sub(r"\s", "", texto_da_pagina).upper()


def _chassi_ja_cadastrado_no_curso(texto_da_pagina: str, curso: str) -> bool:
    minusculo = texto_da_pagina.lower()
    return _MENSAGEM_CHASSI_JA_CADASTRADO in minusculo and f"curso: {curso.lower()}" in minusculo


def _perguntas_na_tela(texto_da_pagina: str, perguntas: tuple[str, ...]) -> tuple[str, ...]:
    pagina = _normalizar(texto_da_pagina)
    return tuple(p for p in perguntas if _normalizar(p) in pagina)


def _ler_resultado_da_avaliacao(texto_da_pagina: str, rotulo_data: str,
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


def _literal_xpath(texto: str) -> str:
    return f'"{texto}"' if '"' not in texto else f"'{texto}'"


class PaginasMomentoMagico:
    def __init__(self, pagina: Page, configuracoes: Configuracoes) -> None:
        self._pagina = pagina
        self._c = configuracoes
        self._m = configuracoes.momento_magico
        self._url_inicial: str | None = None
        self._indicador_antes: str | None = None
        self._dialogos: list[str] = []
        self._observando_dialogos = False
        self._respostas_conferidas = False
        self._respostas_marcadas: set[str] = set()
        self._estado_avaliacao: str | None = None
        self._chassi_atual: str | None = None
        self._matricula_sem_associacao = False
        self._saindo_da_pagina = False
        self._janela_do_curso_fechada = False
        self._janela_do_curso_falhou = False


    def voltar_ao_inicio(self) -> None:
        if not self._url_inicial:
            return
        self._saindo_da_pagina = True
        try:
            self._pagina.goto("about:blank")
            self._pagina.goto(self._url_inicial, wait_until="load")
        finally:
            self._saindo_da_pagina = False
        situacao = self._situacao_na_pagina_inicial()
        if situacao is None:
            raise RuntimeError(f"A página inicial não carregou. {self._estado_atual()}"
                               f"{self._print_de_tela('pagina_inicial')}")
        log_event(_log, logging.INFO, "pagina_inicial.carregada", situacao=situacao, url=self._pagina.url)

    def matricular(self, chassi: str) -> ResultadoDaEtapa:
        if self._url_inicial is None:
            self._url_inicial = self._pagina.url
        self._chassi_atual = chassi
        self._matricula_sem_associacao = False
        self._observar_dialogos()
        return self._proteger("matricula", lambda: self._matricular(chassi))

    def assistir_video(self) -> ResultadoDaEtapa:
        return self._proteger("video", self._assistir_video)

    def abrir_avaliacao(self) -> ResultadoDaEtapa:
        return self._proteger("avaliacao", self._abrir_avaliacao)

    def responder_avaliacao(self) -> ResultadoDaEtapa:
        return self._proteger("resposta_avaliacao", self._responder_avaliacao)

    def enviar_avaliacao(self) -> ResultadoDaEtapa:
        return self._proteger("envio_avaliacao", self._enviar_avaliacao)

    def verificar_conclusao(self) -> ResultadoDaEtapa:
        return self._proteger("conclusao", self._verificar_conclusao)


    def _matricular(self, chassi: str) -> ResultadoDaEtapa:
        if self._sessao_perdida():
            return self._falhou("matricula", _SESSAO_PERDIDA, StatusDaEtapa.BLOQUEADO)
        situacao = self._situacao_na_pagina_inicial()
        if situacao == "em_andamento":
            return self._retomar(chassi)
        if situacao == "nao_matriculado":
            return self._matricular_pelo_catalogo(chassi)
        m = self._m
        if palavra := encontrar_palavra_de_bloqueio(self._texto_da_pagina()):
            return self._falhou("matricula", f"Verificação de segurança na página inicial ({palavra!r}).",
                                StatusDaEtapa.BLOQUEADO)
        return self._falhou("matricula", f"A página inicial não mostra {m.texto_curso!r} em "
                                         f"{m.texto_secao_cursos_em_andamento!r} nem a mensagem "
                                         f"{m.texto_nao_matriculado!r}. O catálogo não é procurado "
                                         f"por outro caminho.")

    def _situacao_na_pagina_inicial(self) -> str | None:
        m = self._m
        try:
            situacao = self._pagina.wait_for_function(
                _JS_SITUACAO_INICIAL,
                arg=[m.texto_secao_cursos_em_andamento, m.texto_curso, m.texto_continuar_estudando,
                     m.texto_nao_matriculado])
        except PlaywrightTimeout:
            return None
        return situacao.json_value()

    def _retomar(self, chassi: str) -> ResultadoDaEtapa:
        m, pagina = self._m, self._pagina
        card = pagina.locator("[data-bot-continuar]").first.evaluate(_JS_TEXTO_DO_CARD, m.texto_curso)
        no_card = _chassi_na_pagina(card or "", chassi)
        self._clicar("continuar_estudando", pagina.locator("[data-bot-continuar]"))
        try:
            pagina.wait_for_function(_JS_CURSO_ABERTO, arg=[m.texto_topico_video, m.texto_avaliacao,
                                                            *m.indicadores_de_conclusao])
        except PlaywrightTimeout:
            pass
        return self._continuar_curso_em_andamento(chassi, no_card, f"por {m.texto_continuar_estudando!r}")

    def _continuar_curso_em_andamento(self, chassi: str, no_card: bool, origem: str) -> ResultadoDaEtapa:
        m, pagina = self._m, self._pagina
        texto = self._texto_da_pagina()
        if palavra := encontrar_palavra_de_bloqueio(texto):
            return self._falhou("matricula", f"Verificação de segurança ao retomar o curso ({palavra!r}).",
                                StatusDaEtapa.BLOQUEADO)
        if self._sessao_perdida():
            return self._falhou("matricula", _SESSAO_PERDIDA, StatusDaEtapa.BLOQUEADO)
        indicador = _encontrar_indicador(texto, m.indicadores_de_conclusao)
        if not indicador and not self._curso_aberto(texto):
            return self._falhou("matricula", f"A página do curso não abriu ao retomar {origem}.")
        no_curso = _chassi_na_pagina(texto, chassi)
        log_event(_log, logging.INFO, "matricula.associacao", chassi=chassi, no_card=no_card,
                  na_pagina_do_curso=no_curso)
        if not (no_card or no_curso):
            self._matricula_sem_associacao = True
            log_event(_log, logging.WARNING, "matricula.retomada_sem_associacao", chassi=chassi,
                      mensagem="A matrícula em andamento não identifica o chassi recebido; o treinamento será retomado, "
                               "mas sua conclusão não será atribuída a este chassi.")
            if indicador:
                return self._falhou("matricula", f"O portal já mostra a conclusão de um curso em andamento "
                                                 f"({indicador!r}) que não identifica o chassi {chassi}. Nada foi "
                                                 f"atribuído a este chassi; ele não foi treinado e volta para a fila.",
                                    StatusDaEtapa.ERRO)
            return ResultadoDaEtapa(StatusDaEtapa.SUCESSO,
                                    f"Curso em andamento retomado {origem}, sem "
                                    f"associação confirmada com o chassi {chassi}. O treinamento será concluído, "
                                    f"mas o resultado deste chassi permanecerá como falha temporária.")
        if indicador:
            return ResultadoDaEtapa(StatusDaEtapa.JA_CONCLUIDO,
                                    f"Curso em andamento retomado e o portal já mostra a conclusão "
                                    f"({indicador!r}); nada foi repetido. URL: {pagina.url}")
        return ResultadoDaEtapa(StatusDaEtapa.SUCESSO,
                                f"Curso já em andamento retomado {origem}, sem "
                                f"nova matrícula; o chassi {chassi} aparece "
                                f"{'no card' if no_card else 'na página do curso'}. URL: {pagina.url}")

    def _curso_aberto(self, texto: str) -> bool:
        m, minusculo = self._m, texto.lower()
        return (self._pagina.locator("video").count() > 0 or m.texto_topico_video.lower() in minusculo
                or m.texto_avaliacao.lower() in minusculo)

    def _matricular_pelo_catalogo(self, chassi: str) -> ResultadoDaEtapa:
        m, pagina = self._m, self._pagina
        mensagem = pagina.get_by_text(m.texto_nao_matriculado).locator(
            f"xpath=ancestor-or-self::*[.//*[normalize-space()={_literal_xpath(m.texto_link_catalogo)}]][1]")
        self._clicar("catalogo", mensagem.get_by_text(m.texto_link_catalogo, exact=True))
        self._clicar("curso", pagina.get_by_text(m.texto_curso, exact=True))
        self._clicar("detalhes", pagina.get_by_text(m.texto_detalhes))
        matricular = pagina.get_by_text(m.texto_matricular).locator("visible=true")
        try:
            matricular.first.wait_for(state="visible")
        except PlaywrightTimeout:
            pass
        historico = pagina.get_by_text(m.texto_meu_historico).locator("visible=true").count() > 0
        log_event(_log, logging.INFO, "matricula.pagina_do_curso", meu_historico=historico,
                  matricule_se=matricular.count() > 0)
        if not matricular.count():
            if self._curso_aberto(self._texto_da_pagina()):
                log_event(_log, logging.WARNING, "matricula.curso_em_andamento_fora_da_pagina_inicial", chassi=chassi,
                          mensagem="A página inicial informou que não há matrícula, mas o curso já está em andamento.")
                return self._continuar_curso_em_andamento(chassi, False, "pela página do curso")
            return self._falhou("matricula", f"A página do curso não mostra {m.texto_matricular!r} "
                                             f"({m.texto_meu_historico!r} {'presente' if historico else 'ausente'}) "
                                             f"nem o curso em andamento. O chassi {chassi} não foi treinado e "
                                             f"volta para a fila.", StatusDaEtapa.ERRO)
        self._clicar("matricular", matricular)
        self._clicar("sem_qr_code", pagina.get_by_text(m.texto_sem_qr_code))
        self._digitar_chassi(chassi)
        texto = self._texto_da_pagina().lower()
        faltando = [item for item, ok in (
            (f"chassi {chassi} no campo", _chassi_na_pagina(self._chassi_na_ficha() or "", chassi)),
            (f"Curso: {m.texto_curso}", f"curso: {m.texto_curso.lower()}" in texto),
            (f"Turma: {m.texto_curso}", f"turma: {m.texto_curso.lower()}" in texto)) if not ok]
        if faltando:
            return self._falhou("matricula", f"A ficha não confere antes de salvar (faltando: {faltando}). "
                                             f"{m.texto_salvar!r} não foi clicado.")
        self._clicar("salvar", pagina.get_by_role("button", name=m.texto_salvar))

        try:
            pagina.wait_for_function(_JS_DESFECHO_MATRICULA,
                                     arg=[_MENSAGEM_MATRICULA_CONFIRMADA, _PREFIXO_ERRO_MATRICULA])
        except PlaywrightTimeout:
            pass
        desfecho = self._classificar_matricula(self._texto_da_pagina(), m.texto_curso, m.indicadores_de_conclusao,
                                               self._chassi_na_ficha(), chassi)
        if desfecho is None:
            return self._falhou("matricula", "Matrícula não confirmada pelo portal.")
        status, mensagem = desfecho
        if status is StatusDaEtapa.FALHA and _chassi_ja_cadastrado_no_curso(self._texto_da_pagina(), m.texto_curso):
            return self._consultar_curso_ja_cadastrado(chassi, mensagem)
        if status is StatusDaEtapa.FALHA:
            return self._falhou("matricula", mensagem)
        return ResultadoDaEtapa(status, f"{mensagem} URL: {pagina.url}")

    def _classificar_matricula(self, texto_da_pagina: str, curso: str,
                               indicadores_de_conclusao: tuple[str, ...] = (),
                               chassi_na_ficha: str | None = None,
                               chassi: str | None = None) -> tuple[StatusDaEtapa, str] | None:
        minusculo = texto_da_pagina.lower()
        if _MENSAGEM_MATRICULA_CONFIRMADA in minusculo:
            return StatusDaEtapa.SUCESSO, "Matrícula salva."
        linha_de_erro = next((linha.strip() for linha in texto_da_pagina.splitlines()
                              if _PREFIXO_ERRO_MATRICULA in linha.lower()), None)
        if linha_de_erro is None:
            return None
        if _MENSAGEM_CHASSI_JA_CADASTRADO in linha_de_erro.lower() and _chassi_ja_cadastrado_no_curso(texto_da_pagina, curso):
            indicador = _encontrar_indicador(texto_da_pagina, indicadores_de_conclusao)
            if indicador:
                return (StatusDaEtapa.JA_CONCLUIDO,
                        f"Chassi já cadastrado em '{curso}' e o portal mostra a conclusão "
                        f"({indicador!r}): {linha_de_erro}")
            if self._chassi_duplicado_no_curso(texto_da_pagina, curso, chassi_na_ficha, chassi):
                return (StatusDaEtapa.JA_CONCLUIDO,
                        f"Chassi já cadastrado e concluído no curso: {linha_de_erro} (curso e turma '{curso}', "
                        f"chassi {chassi} na ficha). Nada foi salvo de novo.")
            return (StatusDaEtapa.FALHA,
                    f"Chassi já cadastrado em '{curso}', mas o portal não confirmou que o treinamento "
                    f"foi concluído; verifique no portal: {linha_de_erro}")
        return StatusDaEtapa.FALHA, f"O portal recusou a matrícula: {linha_de_erro}"

    def _chassi_duplicado_no_curso(self, texto_da_pagina: str, curso: str, chassi_na_ficha: str | None,
                                   chassi: str | None) -> bool:
        if not (chassi_na_ficha and chassi):
            return False
        return (_chassi_ja_cadastrado_no_curso(texto_da_pagina, curso)
                and f"turma: {curso.lower()}" in texto_da_pagina.lower()
                and re.sub(r"\s", "", chassi_na_ficha).upper() == re.sub(r"\s", "", chassi).upper())

    def _consultar_curso_ja_cadastrado(self, chassi: str, mensagem: str) -> ResultadoDaEtapa:
        m = self._m
        self._print_de_tela("matricula_ja_cadastrado")
        self.voltar_ao_inicio()
        if self._sessao_perdida():
            return self._falhou("matricula", _SESSAO_PERDIDA, StatusDaEtapa.BLOQUEADO)
        situacao = self._situacao_na_pagina_inicial()
        log_event(_log, logging.INFO, "matricula.ja_cadastrado_consultado", situacao=situacao)
        if situacao == "em_andamento":
            return self._retomar(chassi)
        if palavra := encontrar_palavra_de_bloqueio(self._texto_da_pagina()):
            return self._falhou("matricula", f"Verificação de segurança na página inicial ({palavra!r}).",
                                StatusDaEtapa.BLOQUEADO)
        encontrado = (f"mostra {m.texto_nao_matriculado!r}" if situacao == "nao_matriculado"
                      else "não mostra o curso em andamento")
        return self._falhou("matricula", f"{mensagem} Consulta do estado real: a página inicial {encontrado}, "
                                         f"então a conclusão não pôde ser confirmada. Nada foi repetido.")

    def _chassi_na_ficha(self) -> str | None:
        try:
            campo = self._pagina.locator(self._m.seletor_campo_chassi).locator("visible=true").last
            return campo.input_value(timeout=1_000) if campo.count() else None
        except Exception:
            return None

    def _sessao_perdida(self) -> bool:
        try:
            return self._pagina.locator(self._c.seletor_senha).locator("visible=true").count() > 0
        except Exception:
            return False

    def _assistir_video(self) -> ResultadoDaEtapa:
        m, pagina = self._m, self._pagina
        if "feedback-matricula" in pagina.url:
            self._clicar("acessar_curso", pagina.get_by_text(m.texto_acessar_curso))
        video = pagina.locator("video")
        topico = pagina.locator(f"text={m.texto_topico_video}")
        video.or_(topico).first.wait_for(state="attached")
        if indicador := _encontrar_indicador(self._texto_da_pagina(), m.indicadores_video_concluido):
            return ResultadoDaEtapa(StatusDaEtapa.SUCESSO,
                                    f"O portal já mostra a atividade do vídeo concluída ({indicador!r}); "
                                    f"o vídeo não foi reproduzido. A liberação da sequência é conferida "
                                    f"ao abrir a avaliação.")
        if not video.count():
            self._clicar("topico_video", topico.locator("xpath=.."))
        self._observar_dialogos()

        velocidades = (m.velocidade_video, m.velocidade_video_segunda_tentativa)
        recusas: list[str] = []
        for tentativa, velocidade in enumerate(velocidades, 1):
            reproducao = self._reproduzir(velocidade, tentativa)
            if isinstance(reproducao, ResultadoDaEtapa):
                return reproducao
            pagina.wait_for_timeout(m.espera_registro_video_ms)
            saida = self._sair_do_player()
            if isinstance(saida, ResultadoDaEtapa):
                return saida
            if saida is None:
                anterior = f" A reprodução em {velocidades[0]:g}x foi recusada antes." if recusas else ""
                return ResultadoDaEtapa(StatusDaEtapa.SUCESSO,
                                        f"Vídeo reproduzido do início (00:00) ao fim em {velocidade:g}x "
                                        f"({reproducao:.0f}s); o portal não recusou.{anterior} A liberação "
                                        f"da sequência é conferida ao abrir a avaliação.")
            recusas.append(saida)
            log_event(_log, logging.WARNING, "video.recusado", tentativa=tentativa, velocidade=velocidade,
                      mensagem=saida)
            if not pagina.locator("video").locator("visible=true").count():
                return self._falhou("video", f"O portal não registrou o vídeo como concluído: {saida!r}.")
        return self._falhou("video", f"O portal recusou as duas reproduções do vídeo (em "
                                     f"{velocidades[0]:g}x e em {velocidades[1]:g}x): {recusas[-1]!r}. Não há "
                                     f"terceira tentativa; a janela foi respondida com "
                                     f"{m.texto_nao_janela_nao_concluido!r}.")

    def _reproduzir(self, velocidade: float, tentativa: int) -> float | ResultadoDaEtapa:
        m, pagina = self._m, self._pagina
        player = pagina.locator("video").first
        player.wait_for()
        inicial = player.evaluate(_JS_ESTADO_DO_VIDEO)
        if inicial.get("terminou") or (inicial.get("t") or 0) > _TOLERANCIA_POSICAO_S:
            posicao = player.evaluate(_JS_VOLTAR_AO_INICIO)
            log_event(_log, logging.INFO, "video.reiniciado", tentativa=tentativa,
                      posicao_anterior_s=inicial.get("t"), estava_no_fim=inicial.get("terminou"),
                      posicao_atual_s=posicao)
            if posicao is None or posicao > _TOLERANCIA_POSICAO_S:
                return self._falhou("video", f"O player não voltou ao início pelo mecanismo normal "
                                             f"(abriu em {inicial.get('t')}s e ficou em {posicao}s). O "
                                             f"vídeo não foi reproduzido.")
        estado = player.evaluate(_JS_TOCAR, velocidade)
        if isinstance(estado, str):
            return self._falhou("video", f"O vídeo não começou ({estado}).", StatusDaEtapa.ERRO)
        if estado.get("rate") != velocidade:
            return self._falhou("video", f"O player não aceitou a velocidade {velocidade:g}x (ficou em "
                                         f"{estado.get('rate')}x). O vídeo não conta como assistido.")
        log_event(_log, logging.INFO, "video.reproduzindo", tentativa=tentativa, velocidade=estado.get("rate"),
                  posicao_inicial_s=estado.get("t"), duracao_s=estado.get("d"))
        pagina.wait_for_function(_JS_TERMINOU_NA_VELOCIDADE, arg=[player.element_handle(), velocidade],
                                 timeout=m.tempo_limite_video_ms, polling=_INTERVALO_VIDEO_MS)

        final = player.evaluate(_JS_ESTADO_DO_VIDEO)
        trechos = tuple((float(a), float(b)) for a, b in final.get("trechos") or [])
        duracao = final.get("d") or 0.0
        log_event(_log, logging.INFO, "video.terminou", tentativa=tentativa, posicao_s=final.get("t"),
                  duracao_s=duracao, velocidade=final.get("rate"),
                  velocidade_reposta=player.evaluate(_JS_VELOCIDADE_REPOSTA), trechos=trechos)
        if not self._reproducao_integral(trechos, duracao, _TOLERANCIA_POSICAO_S):
            return self._falhou("video", f"O player chegou ao fim, mas o que foi reproduzido nesta sessão "
                                         f"não cobre o vídeo inteiro (trechos {trechos}, duração "
                                         f"{duracao}s). O vídeo não conta como assistido.")
        return float(duracao)

    def _reproducao_integral(self, trechos: tuple[tuple[float, float], ...], duracao: float,
                             tolerancia_s: float = 1.0) -> bool:
        if not duracao or duracao != duracao or duracao <= 0 or duracao == float("inf"):
            return False
        coberto_ate = 0.0
        for inicio, fim in sorted(trechos):
            if inicio > coberto_ate + tolerancia_s:
                return False
            coberto_ate = max(coberto_ate, fim)
        return coberto_ate >= duracao - tolerancia_s

    def _sair_do_player(self) -> str | ResultadoDaEtapa | None:
        m, pagina = self._m, self._pagina
        self._dialogos.clear()
        fechar = pagina.locator(m.seletor_fechar_video).locator("visible=true")
        if fechar.count():
            self._clicar("fechar_video", fechar)
        else:
            self._clicar("proximo", pagina.get_by_role("button", name=m.texto_proximo).or_(
                pagina.get_by_role("link", name=m.texto_proximo)))
        sinais = [*m.indicadores_video_nao_concluido, m.texto_avaliacao, m.texto_aviso_tentativa_unica,
                  *m.perguntas_da_avaliacao]
        try:
            pagina.wait_for_function(_JS_ALGUM_TEXTO_SEM_ACENTO, arg=sinais, timeout=_ESPERA_RESPOSTA_AO_FECHAR_MS)
        except PlaywrightTimeout:
            pass
        janela = pagina.evaluate(_JS_MARCAR_BOTAO_NA_JANELA, [
            [m.titulo_janela_nao_concluido, *m.indicadores_video_nao_concluido],
            m.texto_nao_janela_nao_concluido, [m.texto_sim_janela_nao_concluido]])
        if janela and janela.get("erro"):
            return self._falhou("video", f"A janela de vídeo não concluído é ambígua ({janela['erro']}): "
                                         f"nenhum botão foi clicado.")
        if janela:
            log_event(_log, logging.WARNING, "video.janela_nao_concluido", mensagem=janela["texto"])
            self._clicar("nao_janela_nao_concluido", pagina.locator("[data-bot-alvo]"))
            try:
                pagina.wait_for_function(f"textos => !({_JS_ALGUM_TEXTO_SEM_ACENTO})(textos)",
                                         arg=list(m.indicadores_video_nao_concluido),
                                         timeout=_ESPERA_RESPOSTA_AO_FECHAR_MS)
            except PlaywrightTimeout:
                return self._falhou("video", "A janela de vídeo não concluído continuou aberta depois do "
                                             f"{m.texto_nao_janela_nao_concluido!r}.")
            return janela["texto"]
        if self._dialogos:
            return self._dialogos[-1]
        return _encontrar_indicador(self._texto_da_pagina(), m.indicadores_video_nao_concluido, ignorar_acentos=True)

    def _janela_nao_concluido_aberta(self) -> bool:
        try:
            return bool(self._pagina.evaluate(_JS_ALGUM_TEXTO_SEM_ACENTO, list(self._m.indicadores_video_nao_concluido)))
        except Exception:
            return False

    def _abrir_avaliacao(self) -> ResultadoDaEtapa:
        m, pagina = self._m, self._pagina
        self._respostas_conferidas = False
        self._estado_avaliacao = None
        self._reiniciar_estado_da_avaliacao()
        if self._janela_nao_concluido_aberta():
            return self._falhou("avaliacao", "A janela de vídeo não concluído está aberta: o portal não aceitou "
                                             "o vídeo. A avaliação não foi aberta.")
        if pagina.locator("video").locator("visible=true").count():
            saida = self._sair_do_player()
            if isinstance(saida, ResultadoDaEtapa):
                return saida
            if saida is not None:
                return self._falhou("avaliacao", f"O portal recusou o vídeo ao sair do player ({saida!r}). A "
                                                 f"avaliação não foi aberta.")
        bloqueios = (*m.indicadores_sequencia_bloqueada, *m.indicadores_video_nao_concluido)
        sinais = [m.texto_aviso_tentativa_unica, *bloqueios, *m.indicadores_de_conclusao, *m.perguntas_da_avaliacao]
        if not pagina.evaluate(_JS_ALGUM_TEXTO_SEM_ACENTO, sinais):
            self._clicar("avaliacao", pagina.get_by_text(m.texto_avaliacao))
        try:
            pagina.wait_for_function(_JS_ALGUM_TEXTO, arg=sinais)
        except PlaywrightTimeout:
            pass
        texto = self._texto_da_pagina()
        if bloqueio := _encontrar_indicador(texto, bloqueios, ignorar_acentos=True):
            return self._falhou("avaliacao", f"A sequência obrigatória continua bloqueada ({bloqueio!r}): o "
                                             f"portal não registrou o vídeo como concluído. A avaliação "
                                             f"não foi iniciada.")
        com_aviso = self._janela_do_aviso().count() > 0
        na_tela = _perguntas_na_tela(texto, m.perguntas_da_avaliacao)
        com_finalizar = pagina.get_by_text(m.texto_finalizar_avaliacao,
                                           exact=True).locator("visible=true").count() > 0
        concluida = _encontrar_indicador(texto, m.indicadores_de_conclusao)
        sinais = (f"aviso={'sim' if com_aviso else 'não'}, perguntas da avaliação na tela={len(na_tela)}, "
                  f"'{m.texto_finalizar_avaliacao}' visível={'sim' if com_finalizar else 'não'}, "
                  f"aprovação={'sim' if concluida else 'não'}")
        log_event(_log, logging.INFO, "avaliacao.estado_lido", aviso=com_aviso, perguntas=len(na_tela),
                  finalizar=com_finalizar, aprovacao=bool(concluida))
        if concluida:
            if com_aviso or na_tela:
                return self._falhou("avaliacao", f"Estado da avaliação contraditório ({sinais}). Nada foi "
                                                 f"clicado.", StatusDaEtapa.BLOQUEADO)
            return ResultadoDaEtapa(StatusDaEtapa.JA_CONCLUIDO,
                                    f"A avaliação já está concluída: o portal mostra {concluida!r}. Nada foi "
                                    f"respondido nem enviado. URL: {pagina.url}")
        self._indicador_antes = None
        if com_aviso:
            self._estado_avaliacao = "aviso"
            aviso = pagina.get_by_text(m.texto_aviso_tentativa_unica).locator("visible=true").first
            return ResultadoDaEtapa(StatusDaEtapa.SUCESSO,
                                    f"Avaliação aberta no aviso de tentativa única, sem resposta: "
                                    f"{aviso.inner_text().strip()!r}. URL: {pagina.url}")
        if len(na_tela) == 1 and com_finalizar:
            self._estado_avaliacao = "aberta"
            return ResultadoDaEtapa(StatusDaEtapa.SUCESSO,
                                    f"Avaliação já aberta na pergunta {na_tela[0]!r}, sem resposta do bot. "
                                    f"URL: {pagina.url}")
        return self._falhou("avaliacao", f"Não foi possível identificar com segurança o estado da avaliação "
                                         f"({sinais}). Nada foi clicado e a tentativa não foi iniciada.",
                            StatusDaEtapa.BLOQUEADO)

    def _janela_do_aviso(self) -> Locator:
        m, pagina = self._m, self._pagina
        pagina.evaluate(_JS_LOCALIZAR_JANELA_DO_AVISO,
                        [m.texto_aviso_tentativa_unica, m.texto_iniciar_avaliacao])
        return pagina.locator('[data-bot-janela-aviso="1"]').locator("visible=true")

    def _janela_finalizar(self) -> Locator:
        m, pagina = self._m, self._pagina
        confirmar = pagina.get_by_role("button", name=m.texto_confirmar_finalizar, exact=True)
        return (pagina.locator("div, section, form, dialog, [role=dialog]")
                .filter(has_text=m.titulo_janela_finalizar)
                .filter(has_text=m.mensagem_janela_finalizar)
                .filter(has=confirmar)
                .locator("visible=true"))

    def _texto_da_janela_finalizar(self) -> str | None:
        janelas = self._janela_finalizar()
        if not janelas.count():
            return None
        return janelas.last.inner_text().strip()

    def _responder_avaliacao(self) -> ResultadoDaEtapa:
        m, pagina = self._m, self._pagina
        if self._sessao_perdida():
            return self._falhou("resposta_avaliacao", _SESSAO_PERDIDA, StatusDaEtapa.BLOQUEADO)
        if self._janela_nao_concluido_aberta():
            return self._falhou("resposta_avaliacao", "O portal recusou o vídeo; a avaliação não será respondida.")

        gabarito = Gabarito(
            tuple(RespostaValidada(pergunta, "SIM") for pergunta in m.perguntas_da_avaliacao),
            m.quantidade_de_perguntas,
        )
        if len(gabarito.respostas) != m.quantidade_de_perguntas:
            return self._falhou("resposta_avaliacao", "O gabarito não corresponde à quantidade de perguntas.",
                                StatusDaEtapa.BLOQUEADO)

        if self._estado_avaliacao == "aviso" or self._janela_do_aviso().count():
            janelas = self._janela_do_aviso()
            if janelas.count() != 1:
                return self._falhou("resposta_avaliacao", "O aviso de tentativa única está ambíguo; nada foi clicado.",
                                    StatusDaEtapa.BLOQUEADO)
            botoes = janelas.first.get_by_role("button", name=m.texto_iniciar_avaliacao, exact=True)
            if botoes.count() != 1:
                return self._falhou("resposta_avaliacao", "O botão para iniciar a avaliação não é único; nada foi clicado.",
                                    StatusDaEtapa.BLOQUEADO)
            self._clicar("iniciar_avaliacao", botoes)
            self._estado_avaliacao = "aberta"
            try:
                pagina.get_by_text(gabarito.respostas[0].pergunta, exact=True).locator("visible=true").wait_for(
                    state="visible", timeout=self._c.tempo_limite_ms)
            except PlaywrightTimeout:
                return self._falhou("resposta_avaliacao",
                                    "A primeira pergunta não apareceu após iniciar a avaliação.")

        if self._estado_avaliacao != "aberta" and not _perguntas_na_tela(
            self._texto_da_pagina(), m.perguntas_da_avaliacao):
            return self._falhou("resposta_avaliacao", "A avaliação não está aberta em uma pergunta identificável.",
                                StatusDaEtapa.BLOQUEADO)

        self._dialogos.clear()
        self._respostas_conferidas = False
        self._respostas_marcadas.clear()
        for indice, resposta in enumerate(gabarito.respostas):
            resultado = self._marcar_resposta_da_pergunta(resposta.pergunta, resposta.alternativa, indice)
            if isinstance(resultado, ResultadoDaEtapa):
                return resultado
            self._respostas_marcadas.add(resposta.pergunta)
            log_event(_log, logging.INFO, "avaliacao.resposta_marcada",
                      chassi=self._chassi_atual, pergunta=indice + 1, alternativa=resposta.alternativa,
                      ja_selecionada=resultado)

        if len(self._respostas_marcadas) != m.quantidade_de_perguntas:
            return self._falhou("resposta_avaliacao", "Nem todas as respostas foram marcadas; a avaliação não será enviada.",
                                StatusDaEtapa.BLOQUEADO)

        self._respostas_conferidas = True
        log_event(_log, logging.INFO, "avaliacao.respostas_conferidas",
                  chassi=self._chassi_atual, quantidade=len(self._respostas_marcadas))
        return ResultadoDaEtapa(StatusDaEtapa.SUCESSO,
                                f"As {len(self._respostas_marcadas)} respostas do gabarito foram selecionadas e conferidas.")

    def _marcar_resposta_da_pergunta(
        self,
        pergunta: str,
        alternativa: str,
        indice: int,
    ) -> bool | ResultadoDaEtapa:
        pagina = self._pagina
        alvo = pagina.evaluate(_JS_LOCALIZAR_ALTERNATIVA, [pergunta, alternativa])
        pergunta_nao_visivel = alvo is None or (
            isinstance(alvo, dict) and alvo.get("erro", "").startswith("0 elementos visíveis")
        )
        if pergunta_nao_visivel and indice > 0:
            avancou = self._avancar_para_proxima_pergunta()
            if avancou:
                try:
                    pagina.wait_for_function(
                        "args => Boolean((" + _JS_LOCALIZAR_ALTERNATIVA + ")(args))",
                        arg=[pergunta, alternativa],
                        timeout=self._c.tempo_limite_ms,
                        )
                except PlaywrightTimeout:
                    pass
                alvo = pagina.evaluate(_JS_LOCALIZAR_ALTERNATIVA, [pergunta, alternativa])

        if alvo is None:
            return self._falhou(
                "resposta_avaliacao",
                f"A pergunta {pergunta!r} ou a alternativa {alternativa!r} não foi localizada com segurança.",
                StatusDaEtapa.BLOQUEADO,
            )
        if alvo.get("erro"):
            return self._falhou("resposta_avaliacao",
                                f"A identificação da alternativa para {pergunta!r} é ambígua: {alvo['erro']}.",
                                StatusDaEtapa.BLOQUEADO)

        if alvo.get("selecionada"):
            return True

        opcao = pagina.locator("[data-bot-resposta]").locator("visible=true")
        if opcao.count() != 1:
            return self._falhou("resposta_avaliacao",
                                f"A alternativa {alternativa!r} da pergunta {pergunta!r} não é única.",
                                StatusDaEtapa.BLOQUEADO)
        self._clicar("responder_pergunta", opcao)
        try:
            pagina.wait_for_function(_JS_RESPOSTA_SELECIONADA, timeout=self._c.tempo_limite_ms)
        except PlaywrightTimeout:
            return self._falhou("resposta_avaliacao",
                                f"O portal não confirmou a seleção de {alternativa!r} para {pergunta!r}.")
        if pagina.evaluate(_JS_RESPOSTA_SELECIONADA) is not True:
            return self._falhou("resposta_avaliacao",
                                f"A alternativa {alternativa!r} da pergunta {pergunta!r} não permaneceu selecionada.")
        return False

    def _avancar_para_proxima_pergunta(self) -> bool:
        m, pagina = self._m, self._pagina
        botoes = pagina.get_by_role("button", name=m.texto_proximo, exact=True).or_(
            pagina.get_by_role("link", name=m.texto_proximo, exact=True)).locator("visible=true")
        if botoes.count() == 1:
            self._clicar("proxima_pergunta", botoes)
            return True

        alvo = pagina.evaluate(_JS_LOCALIZAR_BOTAO_PROXIMA_PERGUNTA)
        if not alvo or not alvo.get("ok"):
            log_event(_log, logging.WARNING, "avaliacao.proxima_pergunta_nao_identificada",
                      detalhe=alvo.get("erro") if isinstance(alvo, dict) else "resultado inesperado")
            return False
        proximo = pagina.locator("[data-bot-proxima-pergunta]").locator("visible=true")
        if proximo.count() != 1:
            return False
        self._clicar("proxima_pergunta", proximo)
        return True

    def _enviar_avaliacao(self) -> ResultadoDaEtapa:
        m, pagina = self._m, self._pagina
        if not self._respostas_conferidas or len(self._respostas_marcadas) != m.quantidade_de_perguntas:
            return self._falhou("envio_avaliacao",
                                "O envio foi impedido porque as respostas não foram todas conferidas.",
                                StatusDaEtapa.BLOQUEADO)
        if self._sessao_perdida():
            return self._falhou("envio_avaliacao", _SESSAO_PERDIDA, StatusDaEtapa.BLOQUEADO)
        if self._janela_nao_concluido_aberta():
            return self._falhou("envio_avaliacao", "O portal recusou o vídeo; a avaliação não será enviada.",
                                StatusDaEtapa.BLOQUEADO)

        finalizadores = pagina.get_by_text(m.texto_finalizar_avaliacao, exact=True).locator("visible=true")
        if finalizadores.count() != 1:
            return self._falhou("envio_avaliacao",
                                f"O botão {m.texto_finalizar_avaliacao!r} não foi identificado de forma única.",
                                StatusDaEtapa.BLOQUEADO)

        self._dialogos.clear()
        self._clicar("finalizar_avaliacao", finalizadores)
        try:
            alvo = pagina.wait_for_function(
                f"a => ({_JS_MARCAR_BOTAO_NA_JANELA})(a)",
                arg=[[m.titulo_janela_finalizar, m.mensagem_janela_finalizar],
                     m.texto_confirmar_finalizar, []],
                timeout=m.tempo_espera_janela_finalizar_ms,
            ).json_value()
        except PlaywrightTimeout:
            return self._falhou("envio_avaliacao",
                                "A janela de confirmação da finalização não apareceu após clicar em finalizar.")

        if not alvo or alvo.get("erro"):
            detalhe = alvo.get("erro") if alvo else "janela não identificada"
            return self._falhou("envio_avaliacao",
                                f"A janela de confirmação está ambígua ({detalhe}); nada foi confirmado.",
                                StatusDaEtapa.BLOQUEADO)

        confirmar = pagina.locator("[data-bot-alvo]").locator("visible=true")
        if confirmar.count() != 1:
            return self._falhou("envio_avaliacao", "O botão de confirmação não é único; nada foi clicado.",
                                StatusDaEtapa.BLOQUEADO)

        self._clicar("confirmar_envio_avaliacao", confirmar)
        try:
            pagina.wait_for_function(
                "([titulo, mensagem]) => { const t = (document.body.innerText || '').replace(/\\s+/g, ' '); "
                "return !t.includes(titulo) && !t.includes(mensagem); }",
                arg=[m.titulo_janela_finalizar, m.mensagem_janela_finalizar],
                timeout=m.tempo_espera_janela_finalizar_ms,
            )
        except PlaywrightTimeout:
            return self._falhou("envio_avaliacao",
                                "O portal não fechou a janela de confirmação após o clique.",
                                StatusDaEtapa.BLOQUEADO)

        log_event(_log, logging.INFO, "avaliacao.enviada", chassi=self._chassi_atual)
        return ResultadoDaEtapa(StatusDaEtapa.SUCESSO,
                                "As respostas foram conferidas e a avaliação foi enviada; aguardando confirmação do portal.")

    def _reiniciar_estado_da_avaliacao(self) -> None:
        self._respostas_marcadas = set()
        self._respostas_conferidas = False


    def _ler_finalizacao(self, texto: str) -> tuple[str, object] | None:
        m = self._m
        if lido := _ler_resultado_da_avaliacao(texto, m.rotulo_data_finalizacao, m.rotulo_nota):
            return "resultado", lido
        if indicador := _encontrar_indicador(texto, m.indicadores_de_conclusao, ignorar_acentos=True):
            return "aprovacao", indicador
        return None

    def _verificar_conclusao(self) -> ResultadoDaEtapa:
        m = self._m
        if not m.indicadores_de_conclusao:
            return self._falhou("conclusao", "Nenhum indicador de conclusão configurado: não é possível "
                                             "conferir a confirmação do portal.")
        if self._indicador_antes:
            return self._falhou("conclusao", f"O indicador de conclusão {self._indicador_antes!r} já "
                                             f"estava na tela antes da resposta, então não prova esta "
                                             f"conclusão.")
        self._janela_do_curso_fechada = False
        self._janela_do_curso_falhou = False
        primeira = self._aguardar_na_tela(self._ler_finalizacao, m.tempo_espera_tela_de_resultado_ms)
        if isinstance(primeira, ResultadoDaEtapa):
            return primeira
        if primeira is None:
            return self._falhou("conclusao", f"A tela de resultado ({m.rotulo_data_finalizacao!r} e "
                                             f"{m.rotulo_nota!r}) não apareceu em "
                                             f"{m.tempo_espera_tela_de_resultado_ms // 1000}s depois da "
                                             f"finalização. {self._estado_atual()}")
        sobre_resultado = ""
        if primeira[0] == "resultado":
            data, nota = primeira[1]
            log_event(_log, logging.INFO, "avaliacao.resultado", data_finalizacao=data, nota=nota)
            sobre_resultado = f" Avaliação finalizada em {data} com nota {nota}."
            if (problema := self._fechar_tela_de_resultado()) is not None:
                return self._falhou("conclusao", f"A avaliação foi finalizada em {data} com nota {nota}, mas "
                                                 f"{problema}. A conclusão do curso não foi conferida. "
                                                 f"{self._estado_atual()}")
            indicador = self._aguardar_na_tela(
                lambda texto: _encontrar_indicador(texto, m.indicadores_de_conclusao, ignorar_acentos=True),
                m.tempo_limite_conclusao_ms)
            if isinstance(indicador, ResultadoDaEtapa):
                return indicador
            if indicador is None:
                return self._falhou("conclusao", f"A avaliação foi finalizada em {data} com nota {nota} e a "
                                                 f"tela de resultado foi fechada, mas a mensagem de aprovação "
                                                 f"não apareceu em {m.tempo_limite_conclusao_ms // 1000}s "
                                                 f"(esperado um de {list(m.indicadores_de_conclusao)}). A nota "
                                                 f"e a data comprovam só o registro da avaliação. "
                                                 f"{self._estado_atual()}")
        else:
            indicador = primeira[1]
            log_event(_log, logging.WARNING, "avaliacao.resultado_nao_exibido", indicador=indicador)
        log_event(_log, logging.INFO, "avaliacao.aprovacao", indicador=indicador)
        sobre_ok = self._confirmar_mensagem_de_aprovacao(indicador)
        janela_fechada = self._fechar_janela_avaliacao_do_curso(
            esperar_ms=m.tempo_espera_janela_avaliacao_do_curso_ms) or self._janela_do_curso_fechada
        sobre_janela = (" Janela de avaliação do curso fechada sem avaliar." if janela_fechada
                        else " Janela de avaliação do curso não pôde ser fechada (diagnóstico no log "
                             "avaliacao.janela_do_curso_nao_fechada)." if self._janela_do_curso_falhou
        else " Janela de avaliação do curso não apareceu.")
        mensagem_conclusao = (f"O portal confirmou a conclusão: {indicador!r}."
                              f"{sobre_resultado}{sobre_ok}{sobre_janela} URL: {self._pagina.url}")
        if self._matricula_sem_associacao:
            log_event(_log, logging.WARNING, "matricula.conclusao_sem_associacao", chassi=self._chassi_atual,
                      mensagem="O treinamento foi concluído, mas não foi possível confirmar que a matrícula "
                               "pertencia ao chassi recebido.")
            return ResultadoDaEtapa(StatusDaEtapa.ERRO,
                                    f"Treinamento de outra matrícula concluído; o chassi {self._chassi_atual} não "
                                    f"foi treinado e volta para a fila. {mensagem_conclusao}")
        return ResultadoDaEtapa(StatusDaEtapa.SUCESSO, mensagem_conclusao)

    def _aguardar_na_tela(self, ler: Callable[[str], object | None], limite_ms: int) -> object | None:
        prazo = time.monotonic() + limite_ms / 1000
        while True:
            self._janela_do_curso_fechada = self._fechar_janela_avaliacao_do_curso() or self._janela_do_curso_fechada
            texto = self._texto_da_pagina()
            if palavra := encontrar_palavra_de_bloqueio(texto):
                return self._falhou("conclusao", f"Verificação de segurança após o envio ({palavra!r}).",
                                    StatusDaEtapa.BLOQUEADO)
            if recusa := self._recusa(texto):
                return self._falhou("conclusao", recusa)
            if (achado := ler(texto)) is not None:
                return achado
            if time.monotonic() >= prazo:
                return None
            self._pagina.wait_for_timeout(_INTERVALO_CONCLUSAO_MS)

    def _estado_atual(self) -> str:
        m = self._m
        try:
            texto = self._texto_da_pagina()
            minusculo = _sem_acentos(texto).lower()
            sinais = [nome for nome, presente in (
                ("tela de resultado", _ler_resultado_da_avaliacao(texto, m.rotulo_data_finalizacao, m.rotulo_nota)),
                ("mensagem de aprovação", _encontrar_indicador(texto, m.indicadores_de_conclusao, ignorar_acentos=True)),
                ("janela de avaliação do curso", _sem_acentos(m.titulo_janela_avaliacao_do_curso).lower() in minusculo),
                ("janela de vídeo não concluído", self._janela_nao_concluido_aberta()),
                ("página inicial", _sem_acentos(m.texto_secao_cursos_em_andamento).lower() in minusculo
                 or _sem_acentos(m.texto_nao_matriculado).lower() in minusculo),
                ("tela de login", self._sessao_perdida())) if presente]
            return (f"Estado atual: {', '.join(sinais) or 'nenhuma tela conhecida'}. "
                    f"URL: {self._pagina.url}")
        except Exception as exc:
            return f"Estado atual não lido ({type(exc).__name__})."

    def _confirmar_mensagem_de_aprovacao(self, indicador: str) -> str:
        m, pagina = self._m, self._pagina
        argumentos = [[indicador], m.texto_ok_aprovacao, []]
        try:
            alvo = pagina.wait_for_function(f"a => ({_JS_MARCAR_BOTAO_NA_JANELA})(a)", arg=argumentos,
                                            timeout=_ESPERA_OK_APROVACAO_MS).json_value()
        except PlaywrightTimeout:
            log_event(_log, logging.WARNING, "avaliacao.aprovacao_sem_ok", texto=m.texto_ok_aprovacao)
            return f" A mensagem de aprovação não tinha {m.texto_ok_aprovacao!r}; nada foi clicado."
        if alvo.get("erro"):
            log_event(_log, logging.WARNING, "avaliacao.ok_ambiguo", detalhe=alvo["erro"])
            return f" {m.texto_ok_aprovacao!r} da aprovação ambíguo ({alvo['erro']}); nada foi clicado."
        try:
            self._clicar("ok_aprovacao", pagina.locator("[data-bot-alvo]"))
            pagina.wait_for_function(f"textos => !({_JS_ALGUM_TEXTO_SEM_ACENTO})(textos)", arg=[indicador],
                                     timeout=_ESPERA_OK_APROVACAO_MS)
        except Exception as exc:
            log_event(_log, logging.WARNING, "avaliacao.ok_da_aprovacao_falhou", erro=type(exc).__name__,
                      mensagem=first_line(exc))
            return f" {m.texto_ok_aprovacao!r} da aprovação clicado, mas a mensagem continuou na tela."
        log_event(_log, logging.INFO, "avaliacao.aprovacao_confirmada")
        return f" {m.texto_ok_aprovacao!r} da aprovação clicado."

    def _fechar_tela_de_resultado(self) -> str | None:
        m, pagina = self._m, self._pagina
        marcado = pagina.evaluate(_JS_MARCAR_X_DO_RESULTADO,
                                  [m.rotulo_data_finalizacao, m.rotulo_nota, m.seletor_fechar_resultado])
        if not marcado.get("ok"):
            return f"o X da tela de resultado não foi identificado com segurança ({marcado.get('erro')}); nada foi clicado"
        self._clicar("fechar_resultado_da_avaliacao", pagina.locator("[data-bot-fechar-resultado]"))
        try:
            pagina.wait_for_function(_JS_RESULTADO_FECHADO, arg=m.rotulo_data_finalizacao,
                                     timeout=m.tempo_espera_fechar_resultado_ms)
        except PlaywrightTimeout:
            return (f"a tela de resultado continuou aberta {m.tempo_espera_fechar_resultado_ms // 1000}s "
                    f"depois do clique no X")
        log_event(_log, logging.INFO, "avaliacao.resultado_fechado", url=pagina.url)
        return None


    def _fechar_janela_avaliacao_do_curso(self, esperar_ms: int = 0) -> bool:
        if self._janela_do_curso_falhou:
            return False
        m, pagina = self._m, self._pagina
        seletor = m.seletor_fechar_janela_avaliacao_do_curso
        prazo = time.monotonic() + esperar_ms / 1000
        while True:
            achados = self._procurar_nos_frames(seletor)
            visiveis = [a for a in achados if a["visiveis"]]
            if visiveis or time.monotonic() >= prazo:
                break
            pagina.wait_for_timeout(_INTERVALO_CONCLUSAO_MS)
        contagem = {a["contexto"]: f"{a['total']} encontrado(s), {a['visiveis']} visível(is)"
                    for a in achados if a["total"]}
        if not visiveis:
            if esperar_ms > 0:
                log_event(_log, logging.INFO, "avaliacao.janela_do_curso_ausente", encontrados=contagem,
                          frames=len(pagina.frames))
            return False
        log_event(_log, logging.INFO, "avaliacao.janela_do_curso_botoes", encontrados=contagem,
                  frames=len(pagina.frames))
        if len(visiveis) != 1 or visiveis[0]["visiveis"] != 1:
            self._diagnosticar_janela_do_curso(f"{sum(a['visiveis'] for a in visiveis)} botões visíveis; "
                                               f"nenhum foi clicado", visiveis[0]["frame"])
            return False
        frame, contexto = visiveis[0]["frame"], visiveis[0]["contexto"]
        botao = frame.locator(seletor)
        espera = m.tempo_espera_janela_avaliacao_do_curso_ms
        try:
            if not botao.is_enabled():
                self._diagnosticar_janela_do_curso("o botão de fechar está visível, mas desabilitado; nada foi clicado", frame)
                return False
            janela = botao.locator("xpath=ancestor::div[contains(@class, 'modal-content')]")
            log_event(_log, logging.INFO, "clique", alvo="fechar_janela_avaliacao_do_curso", contexto=contexto)
            botao.click(timeout=espera)
            botao.wait_for(state="hidden", timeout=espera)
            if janela.count():
                janela.wait_for(state="hidden", timeout=espera)
        except Exception as exc:
            self._diagnosticar_janela_do_curso("o clique ou a confirmação do fechamento da janela falhou", frame, exc)
            return False
        log_event(_log, logging.INFO, "avaliacao.janela_do_curso_fechada", contexto=contexto)
        return True

    def _procurar_nos_frames(self, seletor: str) -> list[dict]:
        achados = []
        for frame in self._pagina.frames:
            try:
                elementos = frame.locator(seletor)
                total = elementos.count()
                visiveis = elementos.locator("visible=true").count() if total else 0
            except Exception:
                continue
            contexto = ("página principal" if frame == self._pagina.main_frame
                        else f"iframe name={frame.name!r} url={frame.url}")
            achados.append({"contexto": contexto, "frame": frame, "total": total, "visiveis": visiveis})
        return achados

    def _diagnosticar_janela_do_curso(self, motivo: str, frame: Frame, exc: Exception | None = None) -> None:
        try:
            html = frame.evaluate(_JS_HTML_DA_JANELA, self._m.seletor_fechar_janela_avaliacao_do_curso)
        except Exception as erro_html:
            html = f"(HTML não lido: {type(erro_html).__name__})"
        log_event(_log, logging.WARNING, "avaliacao.janela_do_curso_nao_fechada", motivo=motivo,
                  url=self._pagina.url, frame_url=frame.url,
                  print=self._print_de_tela("janela_avaliacao_do_curso").removeprefix(" Print: "),
                  html_da_janela=html, erro=f"{type(exc).__name__}: {exc}" if exc else None)
        self._janela_do_curso_falhou = True

    def _observar_dialogos(self) -> None:
        if not self._observando_dialogos:
            self._pagina.on("dialog", self._tratar_dialogo)
            self._observando_dialogos = True

    def _tratar_dialogo(self, dialogo: Dialog) -> None:
        if dialogo.type == "beforeunload" and self._saindo_da_pagina:
            log_event(_log, logging.INFO, "dialogo_de_saida_aceito", mensagem=dialogo.message)
            try:
                dialogo.accept()
            except Exception:
                pass
            return
        self._dialogos.append(dialogo.message)
        log_event(_log, logging.WARNING, "dialogo_recusado", mensagem=dialogo.message)
        try:
            dialogo.dismiss()
        except Exception:
            pass

    def _recusa(self, texto_da_pagina: str) -> str | None:
        if self._dialogos:
            return f"O portal respondeu com um diálogo (recusado, não aceito): {self._dialogos[-1]!r}"
        if indicador := _encontrar_indicador(texto_da_pagina, self._m.indicadores_de_recusa):
            return f"O portal recusou o envio: {indicador!r}"
        return None

    def _clicar(self, nome: str, localizador: Locator) -> None:
        if nome != "nao_janela_nao_concluido" and self._janela_nao_concluido_aberta():
            raise RuntimeError(f"A janela de vídeo não concluído está aberta: o clique em {nome!r} não foi feito.")
        log_event(_log, logging.INFO, "clique", alvo=nome)
        alvo = localizador.locator("visible=true").first
        alvo.wait_for(state="visible")
        alvo.click()
        self._pagina.wait_for_timeout(self._m.pausa_entre_passos_ms)

    def _digitar_chassi(self, chassi: str) -> None:
        campo = self._pagina.locator(self._m.seletor_campo_chassi).locator("visible=true").last
        campo.wait_for(state="visible")
        campo.click()
        if self._c.atraso_digitacao_ms <= 0:
            campo.fill(chassi)
        else:
            campo.press_sequentially(chassi, delay=self._c.atraso_digitacao_ms)
        self._pagina.wait_for_timeout(self._m.pausa_entre_passos_ms)

    def _texto_da_pagina(self) -> str:
        try:
            return self._pagina.inner_text("body")
        except Exception:
            return ""

    def _falhou(self, etapa: str, mensagem: str, status: StatusDaEtapa = StatusDaEtapa.FALHA) -> ResultadoDaEtapa:
        return ResultadoDaEtapa(status, mensagem + self._print_de_tela(etapa))

    def _print_de_tela(self, etapa: str) -> str:
        try:
            os.makedirs(_PASTA_PRINTS, exist_ok=True)
            caminho = os.path.join(_PASTA_PRINTS, f"momento_magico_{etapa}.png")
            self._pagina.screenshot(path=caminho)
            return f" Print: {caminho}"
        except Exception:
            return ""

    def _proteger(self, etapa: str, acao: Callable[[], ResultadoDaEtapa]) -> ResultadoDaEtapa:
        try:
            resultado = acao()
        except PlaywrightTimeout as exc:
            resultado = self._falhou(etapa, f"Tempo esgotado: {first_line(exc)}", StatusDaEtapa.ERRO)
        except Exception as exc:
            resultado = self._falhou(etapa, f"{type(exc).__name__}: {first_line(exc)}", StatusDaEtapa.ERRO)
        if resultado.status in (StatusDaEtapa.FALHA, StatusDaEtapa.ERRO) and self._sessao_perdida():
            return self._falhou(etapa, f"{_SESSAO_PERDIDA} (resultado da etapa: {resultado.status.name}: "
                                       f"{resultado.mensagem})", StatusDaEtapa.BLOQUEADO)
        return resultado


from __future__ import annotations

import logging
import os
import time
from collections.abc import Callable

from playwright.sync_api import Dialog, Frame, Locator, Page, TimeoutError as PlaywrightTimeout

from brasmoto_bots.bots.honda_treinamento.configuracoes import Configuracoes
from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.chassi import Chassi
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.gabarito import Gabarito, RespostaValidada
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_da_etapa import ResultadoDaEtapa
from brasmoto_bots.bots.honda_treinamento.dominio.regras import (
    MENSAGEM_MATRICULA_CONFIRMADA,
    PREFIXO_ERRO_MATRICULA,
    chassi_ja_cadastrado_no_curso,
    chassi_na_pagina,
    classificar_matricula,
    encontrar_indicador,
    ler_resultado_da_avaliacao,
    encontrar_palavra_de_bloqueio,
    perguntas_na_tela,
    reproducao_integral,
    sem_acentos,
)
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
_JS_SELECIONADA = """el => {
    for (let n = el; n && n !== document.body; n = n.parentElement) {
        const entradas = n.querySelectorAll('input[type=radio], input[type=checkbox]');
        if (entradas.length === 1) return entradas[0].checked;
        if (entradas.length > 1) return null;
    }
    return null;
}"""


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
        self._tentativa_iniciada = False
        self._estado_avaliacao: str | None = None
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

    def matricular(self, chassi: Chassi) -> ResultadoDaEtapa:
        if self._url_inicial is None:
            self._url_inicial = self._pagina.url
        self._tentativa_iniciada = False
        return self._proteger("matricula", lambda: self._matricular(chassi))

    def assistir_video(self) -> ResultadoDaEtapa:
        return self._proteger("video", self._assistir_video)

    def abrir_avaliacao(self) -> ResultadoDaEtapa:
        return self._proteger("avaliacao", self._abrir_avaliacao)

    def responder_avaliacao(self, gabarito: Gabarito) -> ResultadoDaEtapa:
        return self._proteger("respostas", lambda: self._responder_avaliacao(gabarito))

    def enviar_avaliacao(self) -> ResultadoDaEtapa:
        return self._proteger("envio", self._enviar_avaliacao)

    def verificar_conclusao(self) -> ResultadoDaEtapa:
        return self._proteger("conclusao", self._verificar_conclusao)


    def _matricular(self, chassi: Chassi) -> ResultadoDaEtapa:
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

    def _retomar(self, chassi: Chassi) -> ResultadoDaEtapa:
        m, pagina = self._m, self._pagina
        card = pagina.locator("[data-bot-continuar]").first.evaluate(_JS_TEXTO_DO_CARD, m.texto_curso)
        no_card = chassi_na_pagina(card or "", chassi.valor)
        self._clicar("continuar_estudando", pagina.locator("[data-bot-continuar]"))
        try:
            pagina.wait_for_function(_JS_CURSO_ABERTO, arg=[m.texto_topico_video, m.texto_avaliacao,
                                                            *m.indicadores_de_conclusao])
        except PlaywrightTimeout:
            pass
        texto = self._texto_da_pagina()
        if palavra := encontrar_palavra_de_bloqueio(texto):
            return self._falhou("matricula", f"Verificação de segurança ao retomar o curso ({palavra!r}).",
                                StatusDaEtapa.BLOQUEADO)
        if self._sessao_perdida():
            return self._falhou("matricula", _SESSAO_PERDIDA, StatusDaEtapa.BLOQUEADO)
        indicador = encontrar_indicador(texto, m.indicadores_de_conclusao)
        if not indicador and not pagina.locator("video").count() \
                and m.texto_topico_video.lower() not in texto.lower() and m.texto_avaliacao.lower() not in texto.lower():
            return self._falhou("matricula", f"A página do curso não abriu depois de "
                                             f"{m.texto_continuar_estudando!r}.")
        no_curso = chassi_na_pagina(texto, chassi.valor)
        log_event(_log, logging.INFO, "matricula.associacao", chassi=chassi.valor, no_card=no_card,
                  na_pagina_do_curso=no_curso)
        if not (no_card or no_curso):
            return self._falhou("matricula", f"Há uma matrícula do Momento Mágico em andamento, mas o chassi "
                                             f"{chassi.valor} não aparece no card nem na página do curso: não "
                                             f"é possível confirmar que ela pertence a este chassi. Nada foi "
                                             f"feito no curso.", StatusDaEtapa.BLOQUEADO)
        if indicador:
            return ResultadoDaEtapa(StatusDaEtapa.JA_CONCLUIDO,
                                    f"Curso em andamento retomado e o portal já mostra a conclusão "
                                    f"({indicador!r}); nada foi repetido. URL: {pagina.url}")
        return ResultadoDaEtapa(StatusDaEtapa.SUCESSO,
                                f"Curso já em andamento retomado por {m.texto_continuar_estudando!r}, sem "
                                f"nova matrícula; o chassi {chassi.valor} aparece "
                                f"{'no card' if no_card else 'na página do curso'}. URL: {pagina.url}")

    def _matricular_pelo_catalogo(self, chassi: Chassi) -> ResultadoDaEtapa:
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
            return self._falhou("matricula", f"A página do curso não mostra {m.texto_matricular!r} "
                                             f"({m.texto_meu_historico!r} {'presente' if historico else 'ausente'}). "
                                             f"O curso não é procurado por outro caminho.")
        self._clicar("matricular", matricular)
        self._clicar("sem_qr_code", pagina.get_by_text(m.texto_sem_qr_code))
        self._digitar_chassi(chassi)
        texto = self._texto_da_pagina().lower()
        faltando = [item for item, ok in (
            (f"chassi {chassi.valor} no campo", chassi_na_pagina(self._chassi_na_ficha() or "", chassi.valor)),
            (f"Curso: {m.texto_curso}", f"curso: {m.texto_curso.lower()}" in texto),
            (f"Turma: {m.texto_curso}", f"turma: {m.texto_curso.lower()}" in texto)) if not ok]
        if faltando:
            return self._falhou("matricula", f"A ficha não confere antes de salvar (faltando: {faltando}). "
                                             f"{m.texto_salvar!r} não foi clicado.")
        self._clicar("salvar", pagina.get_by_role("button", name=m.texto_salvar))

        try:
            pagina.wait_for_function(_JS_DESFECHO_MATRICULA,
                                     arg=[MENSAGEM_MATRICULA_CONFIRMADA, PREFIXO_ERRO_MATRICULA])
        except PlaywrightTimeout:
            pass
        desfecho = classificar_matricula(self._texto_da_pagina(), m.texto_curso, m.indicadores_de_conclusao,
                                         self._chassi_na_ficha(), chassi.valor)
        if desfecho is None:
            return self._falhou("matricula", "Matrícula não confirmada pelo portal.")
        status, mensagem = desfecho
        if status is StatusDaEtapa.FALHA and chassi_ja_cadastrado_no_curso(self._texto_da_pagina(), m.texto_curso):
            return self._consultar_curso_ja_cadastrado(chassi, mensagem)
        if status is StatusDaEtapa.FALHA:
            return self._falhou("matricula", mensagem)
        return ResultadoDaEtapa(status, f"{mensagem} URL: {pagina.url}")

    def _consultar_curso_ja_cadastrado(self, chassi: Chassi, mensagem: str) -> ResultadoDaEtapa:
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
        if indicador := encontrar_indicador(self._texto_da_pagina(), m.indicadores_video_concluido):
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
        if not reproducao_integral(trechos, duracao, _TOLERANCIA_POSICAO_S):
            return self._falhou("video", f"O player chegou ao fim, mas o que foi reproduzido nesta sessão "
                                         f"não cobre o vídeo inteiro (trechos {trechos}, duração "
                                         f"{duracao}s). O vídeo não conta como assistido.")
        return float(duracao)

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
                  *(r.pergunta for r in m.gabarito.respostas)]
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
        return encontrar_indicador(self._texto_da_pagina(), m.indicadores_video_nao_concluido, ignorar_acentos=True)

    def _janela_nao_concluido_aberta(self) -> bool:
        try:
            return bool(self._pagina.evaluate(_JS_ALGUM_TEXTO_SEM_ACENTO, list(self._m.indicadores_video_nao_concluido)))
        except Exception:
            return False

    def _abrir_avaliacao(self) -> ResultadoDaEtapa:
        m, pagina = self._m, self._pagina
        self._respostas_conferidas = False
        self._estado_avaliacao = None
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
        perguntas = [r.pergunta for r in m.gabarito.respostas]
        sinais = [m.texto_aviso_tentativa_unica, *bloqueios, *m.indicadores_de_conclusao, *perguntas]
        if not pagina.evaluate(_JS_ALGUM_TEXTO_SEM_ACENTO, sinais):
            self._clicar("avaliacao", pagina.get_by_text(m.texto_avaliacao))
        try:
            pagina.wait_for_function(_JS_ALGUM_TEXTO, arg=sinais)
        except PlaywrightTimeout:
            pass
        texto = self._texto_da_pagina()
        if bloqueio := encontrar_indicador(texto, bloqueios, ignorar_acentos=True):
            return self._falhou("avaliacao", f"A sequência obrigatória continua bloqueada ({bloqueio!r}): o "
                                             f"portal não registrou o vídeo como concluído. A avaliação "
                                             f"não foi iniciada.")
        com_aviso = self._janela_do_aviso().count() > 0
        na_tela = perguntas_na_tela(texto, m.gabarito.respostas)
        com_finalizar = pagina.get_by_text(m.texto_finalizar_avaliacao,
                                           exact=True).locator("visible=true").count() > 0
        concluida = encontrar_indicador(texto, m.indicadores_de_conclusao)
        sinais = (f"aviso={'sim' if com_aviso else 'não'}, perguntas do gabarito na tela={len(na_tela)}, "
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
                                    f"Avaliação já aberta na pergunta {na_tela[0].pergunta!r}; o aviso de "
                                    f"tentativa única não será clicado. URL: {pagina.url}")
        return self._falhou("avaliacao", f"Não foi possível identificar com segurança o estado da avaliação "
                                         f"({sinais}). Nada foi clicado e a tentativa não foi iniciada.",
                            StatusDaEtapa.BLOQUEADO)

    def _janela_do_aviso(self) -> Locator:
        m, pagina = self._m, self._pagina
        sim = pagina.get_by_role("button", name=m.texto_iniciar_avaliacao, exact=True)
        return (pagina.locator("div, section, form, dialog, [role=dialog]")
                .filter(has_text=m.texto_aviso_tentativa_unica).filter(has=sim).locator("visible=true"))

    def _responder_avaliacao(self, gabarito: Gabarito) -> ResultadoDaEtapa:
        m, pagina = self._m, self._pagina
        if self._estado_avaliacao is None:
            return self._falhou("respostas", "O estado da avaliação não foi identificado: nada foi clicado.",
                                StatusDaEtapa.BLOQUEADO)
        if self._tentativa_iniciada:
            return self._falhou("respostas", "A tentativa única desta avaliação já foi iniciada; o bot não "
                                             "inicia outra.")
        if self._estado_avaliacao == "aviso":
            janelas = self._janela_do_aviso()
            botoes = (janelas.last.get_by_role("button", name=m.texto_iniciar_avaliacao, exact=True)
                      .locator("visible=true") if janelas.count() else None)
            if botoes is None or botoes.count() != 1:
                return self._falhou("respostas", "O aviso de tentativa única não está na tela com exatamente "
                                                 f"um botão {m.texto_iniciar_avaliacao!r}: nada foi clicado.")
            self._tentativa_iniciada = True
            self._clicar("iniciar_avaliacao", botoes)
        else:
            self._tentativa_iniciada = True
            log_event(_log, logging.INFO, "avaliacao.continuando_tentativa_aberta")
        respondidas: list[RespostaValidada] = []
        for numero in range(1, gabarito.quantidade_de_perguntas + 1):
            if numero > 1:
                self._clicar(f"pergunta_{numero}", pagina.get_by_text(str(numero), exact=True))
            texto = self._texto_da_pagina()
            if palavra := encontrar_palavra_de_bloqueio(texto):
                return self._falhou("respostas", f"Verificação de segurança na avaliação ({palavra!r}).",
                                    StatusDaEtapa.BLOQUEADO)
            na_tela = [r for r in perguntas_na_tela(texto, gabarito.respostas) if r not in respondidas]
            if len(na_tela) != 1:
                return self._falhou(
                    "respostas",
                    f"A pergunta {numero} na tela não corresponde exatamente a uma pergunta validada "
                    f"({len(na_tela)} correspondências). Nada mais foi marcado e nada foi enviado: "
                    f"o vendedor deve respondê-la no navegador.", StatusDaEtapa.BLOQUEADO)
            resposta = na_tela[0]
            if (problema := self._marcar(resposta)) is not None:
                return self._falhou("respostas", problema)
            log_event(_log, logging.INFO, "avaliacao.resposta_marcada", pergunta=numero,
                      alternativa=resposta.alternativa)
            respondidas.append(resposta)
        faltando = [r for r in gabarito.respostas if r not in respondidas]
        if len(respondidas) != gabarito.quantidade_de_perguntas or faltando:
            return self._falhou("respostas", f"Respondidas {len(respondidas)} de "
                                             f"{gabarito.quantidade_de_perguntas} perguntas; faltando: "
                                             f"{[r.pergunta for r in faltando]}. Nada foi enviado.")
        self._respostas_conferidas = True
        return ResultadoDaEtapa(StatusDaEtapa.SUCESSO,
                                f"Marcadas as respostas validadas de {len(respondidas)} perguntas: "
                                + "; ".join(f"{r.pergunta!r} -> {r.alternativa}" for r in respondidas))

    def _marcar(self, resposta: RespostaValidada) -> str | None:
        opcao = self._pagina.get_by_text(resposta.alternativa, exact=True).locator("visible=true").first
        opcao.wait_for(state="visible")
        if opcao.evaluate(_JS_SELECIONADA) is True:
            log_event(_log, logging.INFO, "avaliacao.resposta_ja_marcada", alternativa=resposta.alternativa)
            return None
        self._clicar(f"alternativa_{resposta.alternativa}", opcao)
        selecionada = opcao.evaluate(_JS_SELECIONADA)
        if selecionada is False:
            return f"A alternativa {resposta.alternativa!r} foi clicada, mas não ficou selecionada."
        if selecionada is None:
            return (f"A alternativa {resposta.alternativa!r} foi clicada, mas não foi possível conferir "
                    f"se ficou selecionada (nenhum radio/checkbox único associado a ela).")
        return None

    def _enviar_avaliacao(self) -> ResultadoDaEtapa:
        m, pagina = self._m, self._pagina
        if not self._respostas_conferidas:
            return self._falhou("envio", "As respostas desta avaliação não foram todas marcadas e "
                                         "conferidas: \"Finalizar Avaliação\" não foi clicado.")
        self._observar_dialogos()
        self._dialogos.clear()
        self._clicar("finalizar_avaliacao", pagina.get_by_text(m.texto_finalizar_avaliacao, exact=True))
        if falha := self._confirmar_finalizacao():
            return falha
        if recusa := self._recusa(self._texto_da_pagina()):
            return self._falhou("envio", recusa)
        return ResultadoDaEtapa(StatusDaEtapa.SUCESSO,
                                "Envio clicado e nenhuma recusa apareceu (a conclusão é verificada em seguida).")

    def _confirmar_finalizacao(self) -> ResultadoDaEtapa | None:
        m, pagina = self._m, self._pagina
        sim = pagina.get_by_role("button", name=m.texto_confirmar_finalizar, exact=True)
        janelas = (pagina.locator("div, section, form, dialog, [role=dialog]")
                   .filter(has_text=m.titulo_janela_finalizar)
                   .filter(has_text=m.mensagem_janela_finalizar)
                   .filter(has=sim)
                   .locator("visible=true"))
        try:
            janelas.first.wait_for(state="visible", timeout=m.tempo_espera_janela_finalizar_ms)
        except PlaywrightTimeout:
            log_event(_log, logging.WARNING, "avaliacao.confirmacao_final_ausente",
                      titulo=m.titulo_janela_finalizar, espera_ms=m.tempo_espera_janela_finalizar_ms)
            return None
        botoes = janelas.last.get_by_role("button", name=m.texto_confirmar_finalizar,
                                          exact=True).locator("visible=true")
        if botoes.count() != 1:
            return self._falhou("envio", f"A janela {m.titulo_janela_finalizar!r} tem {botoes.count()} "
                                         f"botões {m.texto_confirmar_finalizar!r}: nenhum foi clicado.")
        log_event(_log, logging.INFO, "avaliacao.confirmacao_final", titulo=m.titulo_janela_finalizar)
        self._clicar("confirmar_finalizacao", botoes)
        try:
            janelas.first.wait_for(state="hidden", timeout=m.tempo_espera_janela_finalizar_ms)
        except PlaywrightTimeout:
            return self._falhou("envio", f"A janela {m.titulo_janela_finalizar!r} continuou aberta depois "
                                         f"do clique em {m.texto_confirmar_finalizar!r}.")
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

        def resultado_ou_aprovacao(texto: str) -> tuple[str, object] | None:
            if lido := ler_resultado_da_avaliacao(texto, m.rotulo_data_finalizacao, m.rotulo_nota):
                return "resultado", lido
            if indicador := encontrar_indicador(texto, m.indicadores_de_conclusao, ignorar_acentos=True):
                return "aprovacao", indicador
            return None

        primeira = self._aguardar_na_tela(resultado_ou_aprovacao, m.tempo_espera_tela_de_resultado_ms)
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
                lambda texto: encontrar_indicador(texto, m.indicadores_de_conclusao, ignorar_acentos=True),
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
        return ResultadoDaEtapa(StatusDaEtapa.SUCESSO, f"O portal confirmou a conclusão: {indicador!r}."
                                                       f"{sobre_resultado}{sobre_ok}{sobre_janela} "
                                                       f"URL: {self._pagina.url}")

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
            minusculo = sem_acentos(texto).lower()
            sinais = [nome for nome, presente in (
                ("tela de resultado", ler_resultado_da_avaliacao(texto, m.rotulo_data_finalizacao, m.rotulo_nota)),
                ("mensagem de aprovação", encontrar_indicador(texto, m.indicadores_de_conclusao, ignorar_acentos=True)),
                ("janela de avaliação do curso", sem_acentos(m.titulo_janela_avaliacao_do_curso).lower() in minusculo),
                ("janela de vídeo não concluído", self._janela_nao_concluido_aberta()),
                ("página inicial", sem_acentos(m.texto_secao_cursos_em_andamento).lower() in minusculo
                 or sem_acentos(m.texto_nao_matriculado).lower() in minusculo),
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
        botao = frame.locator(seletor).locator("visible=true").first
        espera = m.tempo_espera_janela_avaliacao_do_curso_ms
        try:
            if not botao.is_enabled():
                self._diagnosticar_janela_do_curso("o botão está visível, mas desabilitado; nada foi clicado", frame)
                return False
            log_event(_log, logging.INFO, "clique", alvo="fechar_janela_avaliacao_do_curso", contexto=contexto)
            botao.click(timeout=espera)
            botao.wait_for(state="hidden", timeout=espera)
        except Exception as exc:
            self._diagnosticar_janela_do_curso("o clique ou o fechamento da janela falhou", frame, exc)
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
            self._pagina.on("dialog", self._recusar_dialogo)
            self._observando_dialogos = True

    def _recusar_dialogo(self, dialogo: Dialog) -> None:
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
        if indicador := encontrar_indicador(texto_da_pagina, self._m.indicadores_de_recusa):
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

    def _digitar_chassi(self, chassi: Chassi) -> None:
        campo = self._pagina.locator(self._m.seletor_campo_chassi).locator("visible=true").last
        campo.wait_for(state="visible")
        campo.click()
        if self._c.atraso_digitacao_ms <= 0:
            campo.fill(chassi.valor)
        else:
            campo.press_sequentially(chassi.valor, delay=self._c.atraso_digitacao_ms)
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

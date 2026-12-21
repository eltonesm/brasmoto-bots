# """PaginasMomentoMagico + SessaoDoNavegador contra uma página local que imita o fluxo do Momento Mágico.
#
# Navegador real, sem rede. Os textos são os vistos no portal em 2026-12-15. O <video> é simulado
# (ele "termina" logo depois do play()), então nenhum arquivo de mídia é necessário.
# Os textos das duas perguntas, a mensagem de conclusão e a janela "Deseja Avaliar ou Comentar sobre
# o curso?" são os dos prints do portal real. NÃO foram vistos no portal e foram inventados só para
# esta página: a estrutura HTML da avaliação, da mensagem e da janela, o texto de recusa, o diálogo
# confirm() e a página do chassi já concluído. Estes testes provam a lógica do bot, não o
# comportamento do portal.
# O teste é pulado quando o navegador não pode ser iniciado. Canal: CANAL_NAVEGADOR_INTEGRACAO
# (padrão "chrome").
# """
# import os
# import tempfile
# import time
# import unittest
# from dataclasses import replace
# from pathlib import Path
#
# from brasmoto_bots.bots.honda_treinamento.aplicacao.casos_de_uso.caso_de_uso_momento_magico import (
#     CasoDeUsoMomentoMagico,
# )
# from brasmoto_bots.bots.honda_treinamento.aplicacao.dto.requisicoes.requisicao_momento_magico import (
#     RequisicaoMomentoMagico,
# )
# from brasmoto_bots.bots.honda_treinamento.configuracoes import Configuracoes, ConfiguracoesMomentoMagico
# from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.etapa_momento_magico import EtapaMomentoMagico
# from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_da_etapa import StatusDaEtapa
# from brasmoto_bots.bots.honda_treinamento.dominio.enumeracoes.status_do_login import StatusDoLogin
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.chassi import Chassi
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.credenciais import Credenciais
# from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_do_login import ResultadoDoLogin
# from brasmoto_bots.bots.honda_treinamento.infraestrutura.navegador.sessao_do_navegador import (
#     FalhaAoAbrirNavegador,
#     SessaoDoNavegador,
# )
# from brasmoto_bots.bots.honda_treinamento.infraestrutura.portal.paginas_momento_magico import (
#     PaginasMomentoMagico,
# )
#
# JA_CADASTRADO = "9C2KC2250VR201046"   # portal: já cadastrado no curso (chassi duplicado: JA_CONCLUIDO)
# CADASTRADO_CAMPO_VAZIO = "9C2KC1670XR000001"  # já cadastrado, mas o campo CHASSI fica vazio após salvar
# JA_CONCLUIDO = "9C2KC2210TR145207"    # cadastrado, e esta página também mostra a conclusão
# RECUSADO = "9C2KC2200VR503023"        # portal: outro erro de matrícula
# NOVO = "9C2JC9610VR080192"
# P1 = "Confirmo que visualizei todo o conteúdo sobre pilotagem com segurança."
# P2 = ("Estou ciente de que a Honda poderá entrar em contato comigo, a fim de validar a "
#       "visualização desse conteúdo.")
# CONCLUSAO = ("Você já navegou por todo o conteúdo e atingiu o aproveitamento necessário para aprovação. "
#              "A partir de agora este curso será mostrado na área de Histórico, junto com os demais "
#              "cursos concluídos.")
# JANELA = "Deseja Avaliar ou Comentar sobre o curso?"
# RECUSA = "Não foi possível enviar a avaliação"
#
# # Página de teste em HTML + JavaScript. Os marcadores %...% são trocados pelas constantes acima.
# _PAGINA = """<!doctype html><html><body>
# <div id="app"></div>
# <script>
# window.simClicked = false;
# window.rateUsed = null;
# const PARAMS = new URLSearchParams(location.search);
# // Quando o portal aceita o vídeo: normal (cobertura + tempo de registro) | so_2x (só a reprodução em
# // 2x) | nunca. Com portal=modal, a recusa é a janela "Atenção" com Não/Sim, como no portal real.
# const ACEITE = PARAMS.get('aceite') || 'normal';
# const SAIDA = PARAMS.get('saida') || 'x';                 // x | proximo (o player não tem X)
# const AVALIACAO = PARAMS.get('avaliacao') || 'aviso';     // aviso | aberta | aprovada
# const JANELA_FINALIZAR = PARAMS.get('finalizar') === 'janela';  // "Avaliação - Finalizar" com Não/Sim
# // Chassi mostrado na matrícula em andamento: propria (NOVO, na página do curso) | card (NOVO, no
# // card da página inicial) | nenhum | outro (outro chassi)
# const MATRICULA = PARAMS.get('matricula') || 'propria';
# const CHASSI_DA_MATRICULA = {propria: '%NOVO%', card: '%NOVO%', outro: '%REFUSED%'}[MATRICULA] || '';
# window.janelasNaoConcluido = 0;    // vezes que a janela "Atenção" de vídeo não concluído abriu
# window.naoClicados = 0;            // cliques no "Não" dessa janela
# window.simSaida = false;           // clique no "Sim" dessa janela (o bot nunca deve clicar)
# window.noPlayer = false;
# window.okAprovacao = false;        // clique no OK da mensagem de aprovação
# window.resultadoFechado = false;   // clique no X da tela de resultado
# window.anteriorClicado = false;    // clique em "Anterior" na tela de resultado (o bot nunca deve clicar)
# window.xDoAviso = false;           // clique no "×" da janela "Aviso" (o bot usa só o OK)
# // Depois do X da tela de resultado (submitMode 'resultado'), como no portal real: a página
# // "Histórico" com a janela "Aviso" da aprovação (aprovacao) ou sem ela (nada).
# const POS_RESULTADO = PARAMS.get('pos_resultado') || 'aprovacao';
# // Janela "Deseja Avaliar..." depois do OK: sim | nao (não aparece) | iframe (dentro de um iframe) |
# // desabilitado ("Fechar" desabilitado) | presa (o clique não fecha a janela)
# const MODO_JANELA_CURSO = PARAMS.get('janela_curso') || 'sim';
# const JANELA_CURSO = MODO_JANELA_CURSO !== 'nao';
# // Botão "Fechar" com o HTML real do portal: o nome acessível é "Fechar a modal" (aria-label).
# const FECHAR_REAL = '<button type="button" aria-label="Fechar a modal" class="btn btn-default '
#   + 'tab-index-visible ng-binding" ng-click="closeModalAvaliarCurso()">Fechar</button>';
# window.janelaFechada = false;      // clique no "Fechar" real da janela
# window.comentarClicado = false;    // clique em "Comentar" (o bot nunca deve clicar)
# const OK_APROVACAO = PARAMS.get('ok') || 'normal';          // normal | duplo (dois OK: ambíguo)
# window.naoFinalizar = false;       // clique no "Não" da janela "Avaliação - Finalizar"
# const NAO_CONCLUIDO_JANELA = 'Você não assistiu o video até o final, portanto, este item será '
#   + 'considerado como não concluído. Deseja realmente sair desta tela?';   // sem acento, como no portal
# function janelaNaoConcluido(aoSair) {
#   window.janelasNaoConcluido++;
#   document.body.insertAdjacentHTML('beforeend', '<div id="mnc"><div class="conteudo"><h4>Atenção</h4><p>'
#     + NAO_CONCLUIDO_JANELA + '</p><button id="mncNao">Não</button><button id="mncSim">Sim</button></div></div>');
#   mncNao.onclick = () => { window.naoClicados++; mnc.remove(); };
#   mncSim.onclick = () => { window.simSaida = true; mnc.remove(); aoSair(); };
# }
# // Navegação dentro do portal (só o "#" muda) com o vídeo pendente: o portal pergunta se quer sair.
# window.addEventListener('hashchange', () => {
#   if (window.noPlayer && !window.atividadeConcluida && MODO_PORTAL === 'modal') janelaNaoConcluido(() => {});
# });
# const app = document.getElementById('app');
# function show(html) { app.innerHTML = html; }
# // Estado da página inicial, escolhido pelo teste em ?estado=... (o portal real é a referência;
# // esta página só simula as situações): nao_matriculado (padrão) | em_andamento |
# // em_andamento_video_concluido | em_andamento_concluido | continuar_quebrado |
# // outro_curso_em_andamento | vazio | captcha | access_denied | sessao_expirada (a página inicial
# // mostra o login) | continuar_pede_login (a sessão expira ao clicar em "Continuar estudando")
# const ESTADO = new URLSearchParams(location.search).get('estado') || 'nao_matriculado';
# const POSICAO_SALVA = Number(new URLSearchParams(location.search).get('posicao') || 0);
# // Vídeo: normal | travado (nunca termina) | falha (play recusado) | salta (pula 100s-200s) |
# // sem_retrocesso (o player ignora a volta ao início) | troca_velocidade (o player volta a 1x aos
# // 150s e avança devagar, para dar tempo de o bot perceber) | sem_velocidade (o player ignora a
# // velocidade pedida e fica em 1x)
# const MODO_VIDEO = new URLSearchParams(location.search).get('video') || 'normal';
# // Registro do portal ao fechar o player: normal | nao_libera (nunca registra, sem mensagem) |
# // dialogo (a recusa vem em um alert nativo)
# const MODO_PORTAL = new URLSearchParams(location.search).get('portal') || 'normal';
# // Tempo mínimo entre o fim do vídeo e o fechamento para o portal registrar (simulado).
# const REGISTRO_MS = Number(new URLSearchParams(location.search).get('registro') || 300);
# // A atividade já está concluída no portal antes de abrir o vídeo.
# window.atividadeConcluida = new URLSearchParams(location.search).get('atividade') === 'concluida';
# window.posicoesPedidas = [];       // posições pedidas ao player (currentTime = ...)
# window.inicioDaReproducao = null;  // posição em que o play() começou
# const NAO_CONCLUIDO = 'Você não assistiu o vídeo até o final, portanto, este item será considerado como não concluído.';
# function cobre(trechos, duracao) {  // o mesmo critério do bot: trechos de 0 até o fim, sem buracos
#   let ate = 0;
#   for (const [a, b] of [...trechos].sort((x, y) => x[0] - y[0])) { if (a > ate + 1) return false; ate = Math.max(ate, b); }
#   return ate >= duracao - 1;
# }
# window.matriculaIniciada = false;  // o bot entrou no catálogo/ficha
# window.salvos = 0;                 // cliques em "Salvar" na ficha
# window.continuarClicado = false;
# window.rodapeClicado = false;      // o "Clique aqui" que NÃO é o da mensagem
# window.outroCursoClicado = false;
# window.playChamado = false;
# window.posicaoAlterada = 0;        // quantas vezes alguém mudou currentTime do vídeo
# const LOGIN = '<p>Sua sessão expirou.</p><input name="login"><input type="password" name="senha"><button>Entrar</button>';
# const CARD_OUTRO = '<div class="card"><p>Pilotagem Segura</p><button id="outro_curso">Continuar estudando</button></div>';
# function portal() {
#   if (sessionStorage.getItem('avisoPendente')) { historico(); return; }  // aprovação não confirmada
#   if (ESTADO === 'nao_matriculado') {
#     show('<p>Você não está matriculado em nenhum curso. <a href="#" id="cat">Clique aqui</a> '
#        + 'para acessar o catálogo de cursos.</p><p>Momento Mágico - último tópico</p>'
#        + '<footer><p>Dúvidas? <a href="#" id="rodape">Clique aqui</a></p></footer>');
#     rodape.onclick = () => { window.rodapeClicado = true; };
#     cat.onclick = () => { window.matriculaIniciada = true; show('<div id="c">Momento Mágico</div>'); c.onclick = details; };
#   } else if (ESTADO.startsWith('em_andamento') || ESTADO === 'continuar_quebrado' || ESTADO === 'continuar_pede_login') {
#     show('<section><h2>Cursos em andamento</h2><div class="card"><p>Momento Mágico</p><p>Progresso: 40%</p>'
#        + (MATRICULA === 'card' ? '<p>Chassi: ' + CHASSI_DA_MATRICULA + '</p>' : '')
#        + '<button id="continuar">Continuar estudando</button></div></section>'
#        + '<section><h2>Cursos recomendados</h2>' + CARD_OUTRO.replace('Continuar estudando', 'Saiba mais') + '</section>');
#     continuar.onclick = () => {
#       window.continuarClicado = true;
#       location.hash = '#/aula/1/saladeaula';
#       if (ESTADO === 'continuar_quebrado') { show(''); return; }
#       if (ESTADO === 'continuar_pede_login') { show(LOGIN); return; }
#       if (ESTADO === 'em_andamento_concluido') { show(chassiDoCurso() + '<p>%CONCLUSAO%</p>'); return; }
#       sala(ESTADO === 'em_andamento_video_concluido');
#     };
#   } else if (ESTADO === 'outro_curso_em_andamento') {
#     show('<section><h2>Cursos em andamento</h2>' + CARD_OUTRO + '</section>');
#     outro_curso.onclick = () => { window.outroCursoClicado = true; };
#   } else if (ESTADO === 'captcha') {
#     show('<p>Para continuar, digite o código de verificação enviado.</p>');
#   } else if (ESTADO === 'access_denied') {
#     show('<h1>Access Denied</h1><p>You do not have permission to access this server.</p>');
#   } else if (ESTADO === 'sessao_expirada') {
#     show(LOGIN);
#   } else {
#     show('<p>Bem-vindo à Academia de Vendas</p>');
#   }
# }
# function chassiDoCurso() {
#   return CHASSI_DA_MATRICULA && MATRICULA !== 'card' ? '<p>Chassi: ' + CHASSI_DA_MATRICULA + '</p>' : '';
# }
# function sala(videoTerminado) {
#   show(chassiDoCurso() + '<div id="topic"><span>Momento Mágico</span><span>Tipo: Recurso</span>'
#      + (window.atividadeConcluida ? '<span>Concluído</span>' : '') + '</div>');
#   topic.onclick = () => player(videoTerminado ? 300 : POSICAO_SALVA, videoTerminado);
# }
# function details() {
#   show('<a href="#" id="s">Saiba mais</a>');
#   s.onclick = () => { show('<button id="m">Matricule-se</button>'); m.onclick = choose; };
# }
# function choose() {
#   show('<button id="q">Ler QR Code</button><button id="n">Preencher sem usar QR Code</button>');
#   n.onclick = form;
# }
# function form() {
#   show('<input type="text" placeholder="busca"><p>CHASSI</p>'
#      + '<p>Curso: Momento Mágico</p><p>Turma: Momento Mágico</p>'
#      + '<p>Insira o número do chassi da motocicleta: *</p><input type="text" id="ch">'
#      + '<button>Cancelar</button><button id="save">Salvar</button>');
#   save.onclick = () => {
#     window.salvos++;
#     const errors = {'%REGISTERED%': 'Número de chassis já cadastrado no curso',
#                     '%REGISTERED_EMPTY%': 'Número de chassis já cadastrado no curso',
#                     '%REFUSED%': 'Chassi não pertence à concessionária'};
#     const limpar = ch.value === '%REGISTERED_EMPTY%';
#     if (errors[ch.value] || ch.value === '%REGISTERED_DONE%') {
#       const p = document.createElement('p');
#       p.textContent = 'Erro ao salvar ficha: ' + (errors[ch.value] || errors['%REGISTERED%']);
#       app.prepend(p);
#       if (limpar) ch.value = '';
#       if (ch.value === '%REGISTERED_DONE%') {
#         const done = document.createElement('p');
#         done.textContent = '%CONCLUSAO%';
#         app.append(done);
#       }
#       return;
#     }
#     location.hash = '#/aprendizagem/feedback-matricula?idMatricula=1';
#     show('<p>Sua ficha de inscrição foi realizada com sucesso!</p><button id="ac">Acessar curso</button>');
#     ac.onclick = () => {
#       location.hash = '#/aula/1/saladeaula';
#       sala(false);
#     };
#   };
# }
# function player(posicao = 0, terminado = false) {
#   // Simula um player HTML5: abre na posição salva (de 300s) ou já no fim, toca em passos de 15s
#   // vezes a velocidade a cada 20ms, registra os trechos reproduzidos (played) e só termina quando
#   // chega a 300s. Ao fechar (X), o "portal" registra a atividade somente se a sessão reproduziu o
#   // vídeo inteiro e o fechamento veio REGISTRO_MS depois do fim.
#   show('<button id="prox">Próximo</button>' + (SAIDA === 'proximo' ? '' : '<button id="x"><i class="fa fa-times"></i></button>')
#        + '<video id="v"></video>');
#   window.noPlayer = true;
#   const DURACAO = 300;
#   let ended = terminado, atual = terminado ? DURACAO : posicao, trechos = [], timer = null, fimEm = null;
#   Object.defineProperty(v, 'ended', {get: () => ended});
#   Object.defineProperty(v, 'duration', {get: () => DURACAO});
#   Object.defineProperty(v, 'currentTime', {get: () => atual, set: x => {
#     window.posicaoAlterada++; window.posicoesPedidas.push(x);
#     if (MODO_VIDEO !== 'sem_retrocesso' || x >= atual) { atual = x; ended = atual >= DURACAO; }
#     setTimeout(() => v.dispatchEvent(new Event('seeked')), 10);
#   }});
#   let velocidade = 1;
#   window.velocidadesUsadas = [];   // velocidade de cada passo da reprodução
#   Object.defineProperty(v, 'playbackRate', {get: () => velocidade, set: x => {
#     if (MODO_VIDEO !== 'sem_velocidade') velocidade = x;
#   }});
#   Object.defineProperty(v, 'played', {get: () => ({length: trechos.length,
#                                                    start: i => trechos[i][0], end: i => trechos[i][1]})});
#   v.pause = () => { clearInterval(timer); };
#   v.play = () => {
#     window.playChamado = true; window.rateUsed = v.playbackRate;
#     if (MODO_VIDEO === 'falha') return Promise.reject(new Error('falha de rede'));
#     if (ended) { ended = false; atual = 0; }   // como no HTML5: play() no fim recomeça
#     window.inicioDaReproducao = atual;
#     trechos.push([atual, atual]);
#     if (MODO_VIDEO === 'travado') return Promise.resolve();
#     timer = setInterval(() => {
#       if (MODO_VIDEO === 'troca_velocidade' && atual >= 150 && !window.velocidadeTrocada) {
#         window.velocidadeTrocada = true; velocidade = 1;
#       }
#       window.velocidadesUsadas.push(v.playbackRate);
#       atual = Math.min(DURACAO, atual + (MODO_VIDEO === 'troca_velocidade' ? 1 : 15) * v.playbackRate);
#       if (MODO_VIDEO === 'salta' && atual > 100 && atual < 200) { atual = 200; trechos.push([200, 200]); }
#       trechos[trechos.length - 1][1] = atual;
#       if (atual >= DURACAO) { ended = true; clearInterval(timer); fimEm = Date.now(); }
#     }, 20);
#     return Promise.resolve();
#   };
#   const sair = peloProximo => {
#     clearInterval(timer);
#     const aceita = ACEITE === 'nunca' ? false : ACEITE === 'so_2x' ? window.rateUsed === 2 : true;
#     const registrou = MODO_PORTAL !== 'nao_libera' && aceita && cobre(trechos, DURACAO)
#                       && fimEm !== null && Date.now() - fimEm >= REGISTRO_MS;
#     if (registrou) window.atividadeConcluida = true;
#     const recusa = !window.atividadeConcluida && MODO_PORTAL !== 'nao_libera';
#     const deixar = () => {
#       window.noPlayer = false; window.saidaPor = peloProximo ? 'proximo' : 'x';
#       if (peloProximo && window.atividadeConcluida) { abrirAvaliacao(); return; }
#       show((recusa && MODO_PORTAL === 'normal' ? '<p>' + NAO_CONCLUIDO + '</p>' : '')
#            + '<a href="#" id="ev">Visualização de Conteúdo</a>');
#       ev.onclick = abrirAvaliacao;
#     };
#     if (recusa && MODO_PORTAL === 'modal') { janelaNaoConcluido(deixar); return; }  // continua no player
#     if (recusa && MODO_PORTAL === 'dialogo') alert(NAO_CONCLUIDO);
#     deixar();
#   };
#   if (window.x) x.onclick = () => sair(false);
#   prox.onclick = () => sair(true);
# }
# function abrirAvaliacao() {
#   if (!window.atividadeConcluida) {
#     show('<h3>Sequência obrigatória não realizada!</h3><p>Visualização de Conteúdo está bloqueado.</p>'
#        + '<p>Para acessar este item é necessário realizar os seguintes itens obrigatórios:</p>'
#        + '<p>1. Momento Mágico</p>');
#     return;
#   }
#   if (AVALIACAO === 'aberta') { window.tentativaEmAndamento = true; question(1); return; }
#   if (AVALIACAO === 'aprovada') { show(HEADER); conclusao(); return; }
#   show(HEADER + '<p>Atenção, você tem apenas uma tentativa para responder esta '
#     + 'avaliação. Tem certeza que deseja responder agora?</p>'
#     + '<button>Cancelar</button><button id="sim">Sim</button>');
#   sim.onclick = () => question(1);
# }
# const HEADER = '<p>Aproveitamento:</p><p id="pct">' + '50,00%' + '</p>';
# window.QUESTIONS = {1: '%Q1%', 2: '%Q2%'};
# window.answers = {};
# window.submitted = false;
# window.estrelas = 0;               // cliques em estrelas da janela de avaliação do curso
# window.outroFechar = false;        // clique no "Fechar" que NÃO é o da janela
# // complete | reject | silent | confirm | sem_janela | somente_janela | somente_percentual | janela_primeiro
# window.submitMode = 'complete';
# window.selectionMode = 'normal';   // normal | ignorar (o clique não marca) | sem_radio
# function conclusao() {
#   app.insertAdjacentHTML('beforeend', '<div id="conclusao"><p>Você já navegou por todo o conteúdo e '
#     + 'atingiu o aproveitamento</p><p>necessário para aprovação. A partir de agora este curso será '
#     + 'mostrado na área de Histórico, junto com os demais cursos concluídos.</p>'
#     + '<button id="okAprov">OK</button></div>');
#   okAprov.onclick = () => { window.okAprovacao = true; document.getElementById('conclusao').remove(); };
# }
# // Tela de resultado como no print do portal real (2026-12-17 16:51): cabeçalho com "Anterior",
# // expandir e o X no canto superior direito; "Primeiro acesso", "Finalizada em" e "Nota"; a
# // pergunta com "Nota da Questão".
# function resultado() {
#   show('<div id="visualizador" style="position:relative;width:1000px">'
#      + '<div style="display:flex;justify-content:space-between"><span>Menu</span><div>'
#      + '<button id="anterior">Anterior</button><button id="expandir"><i class="fa fa-expand"></i></button>'
#      + '<button id="xres"><i class="fa fa-times"></i></button></div></div>'
#      + '<div id="info" style="display:flex"><div>Nome do Aluno: Vendedor Teste</div>'
#      + '<div>Primeiro acesso:<br>17/12/2026 16:50:46</div><div>Finalizada em:<br>17/12/2026 16:50:57</div>'
#      + '<div>Nota:<br>10</div></div><div><span>1</span><span>Nota da Questão</span><span>10</span>'
#      + '<p>%Q1%</p><p>a) NÃO</p><p>b) SIM</p></div><div style="height:300px"></div></div>');
#   anterior.onclick = () => { window.anteriorClicado = true; };
#   xres.onclick = () => {
#     window.resultadoFechado = true;
#     location.hash = '#/historico';
#     historico();
#   };
# }
# function historico() {
#   show('<h2>Histórico</h2><table><tr><th>Cursos</th><th>Status</th><th>Conclusão</th><th>Nota</th></tr>'
#      + '<tr><td>Momento Mágico</td><td>Aprovado</td><td>17/12/2026</td><td>100</td></tr></table>');
#   if (POS_RESULTADO !== 'nada') setTimeout(avisoDeAprovacao, 300);
# }
# // Janela "Aviso" da aprovação (print de 2026-12-17 16:52). Enquanto o OK não é clicado, o portal
# // mostra a janela de novo ao carregar (sessionStorage), por cima do Histórico.
# function avisoDeAprovacao() {
#   sessionStorage.setItem('avisoPendente', '1');
#   const ok = '<button class="ok">OK</button>';
#   document.body.insertAdjacentHTML('beforeend', '<div id="aviso"><div class="conteudo"><h4>Aviso</h4>'
#     + '<button class="close">×</button><p>Você já navegou por todo o conteúdo e atingiu o aproveitamento '
#     + 'necessário para aprovação. A partir de agora este curso será mostrado na área de Histórico, junto '
#     + 'com os demais cursos concluídos.</p>' + (OK_APROVACAO === 'duplo' ? ok + ok : ok) + '</div></div>');
#   aviso.querySelectorAll('.ok').forEach(b => b.onclick = () => {
#     window.okAprovacao = true;
#     sessionStorage.removeItem('avisoPendente');
#     aviso.remove();
#     if (JANELA_CURSO) setTimeout(janela, 300);
#   });
#   aviso.querySelector('.close').onclick = () => { window.xDoAviso = true; aviso.remove(); };
# }
# function janela() {
#   let estrelas = '';
#   for (let i = 1; i <= 5; i++) estrelas += '<span class="estrela" onclick="window.estrelas++">★</span>';
#   const conteudo = '<div class="modal-content"><div><p>%JANELA%</p>' + estrelas
#     + '<textarea id="comentario"></textarea></div><div><button class="comentar">Comentar</button>'
#     + FECHAR_REAL + '</div></div>';
#   if (MODO_JANELA_CURSO === 'iframe') {
#     document.body.insertAdjacentHTML('beforeend', '<iframe id="janela" name="modalAvaliar" '
#       + 'style="width:600px;height:300px"></iframe>');
#     const doc = document.getElementById('janela').contentDocument;
#     doc.open(); doc.write('<body>' + conteudo + '</body>'); doc.close();
#     doc.querySelector('.comentar').onclick = () => { window.comentarClicado = true; };
#     doc.querySelector('button[aria-label]').onclick = () => { window.janelaFechada = true; doc.body.innerHTML = ''; };
#     return;
#   }
#   document.body.insertAdjacentHTML('beforeend', '<div id="janela" class="modal" role="dialog">' + conteudo + '</div>');
#   const modal = document.getElementById('janela');
#   modal.querySelector('.comentar').onclick = () => { window.comentarClicado = true; };
#   const fechar = modal.querySelector('button[aria-label]');
#   if (MODO_JANELA_CURSO === 'desabilitado') { fechar.disabled = true; return; }
#   fechar.onclick = () => {
#     window.janelaFechada = true;
#     if (MODO_JANELA_CURSO !== 'presa') modal.remove();
#   };
# }
# function question(n) {
#   const shown = document.getElementById('pct') ? document.getElementById('pct').textContent : '50,00%';
#   const option = (letter, value) => window.selectionMode === 'sem_radio'
#       ? '<div><span>' + letter + ')</span><span class="alt" data-v="' + value + '">' + value + '</span></div>'
#       : '<label><span>' + letter + ')</span><input type="radio" name="q'
#         + n + '" value="' + value + '"' + (window.answers[n] === value ? ' checked' : '') + '><span>'
#         + value + '</span></label>';
#   show('<button id="outro" onclick="window.outroFechar = true">Fechar</button>'
#      + '<p>Aproveitamento:</p><p id="pct">' + shown + '</p><div>' + n + '</div><p>' + window.QUESTIONS[n]
#      + '</p><p>Alternativas</p>' + option('a', 'SIM') + option('b', 'NÃO')
#      + '<nav><button id="n1">1' + (n === 1 ? ' Atual' : '') + '</button><button id="n2">2'
#      + (n === 2 ? ' Atual' : '') + '</button><button>Revisar</button>'
#      + '<button id="fin">Finalizar Avaliação</button></nav>');
#   document.querySelectorAll('input[type=radio]').forEach(r => {
#       r.onchange = () => { window.answers[n] = r.value; };
#       if (window.selectionMode === 'ignorar') r.onclick = e => e.preventDefault();
#   });
#   document.querySelectorAll('.alt').forEach(a => a.onclick = () => { window.answers[n] = a.dataset.v; });
#   n1.onclick = () => question(1);
#   n2.onclick = () => question(2);
#   fin.onclick = () => {
#     if (!JANELA_FINALIZAR) { enviar(); return; }
#     document.body.insertAdjacentHTML('beforeend', '<div id="jf"><h4>Avaliação - Finalizar</h4>'
#       + '<p>Tem certeza que deseja finalizar a avaliação?</p><button id="jfNao">Não</button>'
#       + '<button id="jfSim">Sim</button></div>');
#     jfNao.onclick = () => { window.naoFinalizar = true; jf.remove(); };
#     jfSim.onclick = () => { jf.remove(); enviar(); };
#   };
#   function enviar() {
#     const mode = window.submitMode;
#     if (mode === 'reject') { app.insertAdjacentHTML('afterbegin', '<p>%REJECTION%: tente novamente</p>'); return; }
#     if (mode === 'confirm' && !confirm('Deseja finalizar a avaliação?')) return;
#     window.submitted = true;
#     if (mode === 'silent') return;
#     setTimeout(() => { document.getElementById('pct').textContent = '100,00%'; }, 300);
#     if (mode === 'somente_percentual') return;
#     if (mode === 'somente_janela') { setTimeout(janela, 300); return; }
#     if (mode === 'sem_janela') { setTimeout(conclusao, 300); return; }
#     if (mode === 'janela_primeiro') { setTimeout(janela, 200); setTimeout(conclusao, 1500); return; }
#     if (mode === 'resultado') { setTimeout(resultado, 300); return; }
#     setTimeout(conclusao, 300);
#     setTimeout(janela, 800);
#   }
# }
# window.simCliques = 0;  // cliques no botão "Sim" que inicia a tentativa única
# document.addEventListener('click', e => { if (e.target.id === 'sim') { window.simClicked = true; window.simCliques++; } });
# portal();
# </script></body></html>""".replace("%REGISTERED_DONE%", JA_CONCLUIDO).replace("%NOVO%", NOVO) \
#     .replace("%REGISTERED_EMPTY%", CADASTRADO_CAMPO_VAZIO).replace("%REGISTERED%", JA_CADASTRADO).replace("%REFUSED%", RECUSADO) \
#     .replace("%Q1%", P1).replace("%Q2%", P2).replace("%REJECTION%", RECUSA) \
#     .replace("%CONCLUSAO%", CONCLUSAO).replace("%JANELA%", JANELA)
#
# class PaginasMomentoMagicoLocalTest(unittest.TestCase):
#     def setUp(self) -> None:
#         self._pasta = tempfile.TemporaryDirectory()
#         self._pasta_anterior = os.getcwd()
#         os.chdir(self._pasta.name)  # os prints de falha vão para a pasta temporária
#         # addCleanup roda na ordem inversa do registro: este, registrado primeiro, roda depois
#         # de fechar todos os navegadores registrados pelos testes.
#         self.addCleanup(self._remover_pasta_temporaria)
#         arquivo = Path(self._pasta.name) / "portal.html"
#         arquivo.write_text(_PAGINA, encoding="utf-8")
#         self.configuracoes = Configuracoes(
#             url_portal=arquivo.as_uri(), usuario="u", senha="p", headless=True,
#             tempo_limite_ms=5_000, canal_navegador=os.getenv("CANAL_NAVEGADOR_INTEGRACAO", "chrome") or None,
#             momento_magico=ConfiguracoesMomentoMagico(
#                 pausa_entre_passos_ms=0, tempo_limite_video_ms=10_000, tempo_limite_conclusao_ms=2_000,
#                 tempo_espera_janela_avaliacao_do_curso_ms=1_500, espera_registro_video_ms=600,
#                 tempo_espera_tela_de_resultado_ms=2_000, tempo_espera_fechar_resultado_ms=2_000,
#                 indicadores_de_recusa=(RECUSA,)))  # gabarito e indicador de conclusão: os padrões reais
#
#     def _remover_pasta_temporaria(self) -> None:
#         os.chdir(self._pasta_anterior)
#         self._pasta.cleanup()
#
#     def _sessao(self) -> SessaoDoNavegador:
#         return SessaoDoNavegador(self.configuracoes)
#
#     def _abrir(self, sessao: SessaoDoNavegador, estado: str = "nao_matriculado", posicao: int = 0,
#                video: str = "normal", portal: str = "normal", atividade: str = "pendente",
#                registro_ms: int = 300, **extras: str):
#         """Entra na sessão (pula o teste se o navegador não abrir) e abre a página local.
#
#         Parâmetros:
#             estado: situação simulada da página inicial (veja ESTADO no JavaScript da página).
#             posicao: posição salva do vídeo, em segundos, ao retomar.
#             video: comportamento do player simulado (veja MODO_VIDEO no JavaScript da página).
#             portal: como o portal simulado registra o vídeo (veja MODO_PORTAL).
#             atividade: "concluida" quando o portal já tem o vídeo registrado antes de abrir.
#             registro_ms: tempo mínimo entre o fim do vídeo e o fechamento para o portal registrar.
#             extras: aceite, saida, avaliacao, finalizar ou matricula (veja PARAMS no JavaScript).
#         """
#         try:
#             pagina = sessao.__enter__()
#         except FalhaAoAbrirNavegador as exc:
#             self.skipTest(str(exc))
#         pagina.goto(f"{self.configuracoes.url_portal}?estado={estado}&posicao={posicao}&video={video}"
#                     f"&portal={portal}&atividade={atividade}&registro={registro_ms}"
#                     + "".join(f"&{chave}={valor}" for chave, valor in extras.items()))
#         return pagina
#
#     def test_fluxo_completo_para_no_aviso_da_avaliacao_sem_responder(self) -> None:
#         sessao = self._sessao()
#         pagina = self._abrir(sessao)
#         try:
#             curso = PaginasMomentoMagico(pagina, self.configuracoes)
#             matricula = curso.matricular(Chassi(NOVO))
#             self.assertIs(matricula.status, StatusDaEtapa.SUCESSO, matricula.mensagem)
#             self.assertEqual(pagina.locator("#ch").count(), 0)  # saiu da ficha
#
#             video = curso.assistir_video()
#             self.assertIs(video.status, StatusDaEtapa.SUCESSO, video.mensagem)
#             self.assertEqual(pagina.evaluate("window.rateUsed"), 1.5)
#
#             avaliacao = curso.abrir_avaliacao()
#             self.assertIs(avaliacao.status, StatusDaEtapa.SUCESSO, avaliacao.mensagem)
#             self.assertIn("apenas uma tentativa", avaliacao.mensagem)
#             self.assertFalse(pagina.evaluate("window.simClicked"))
#             self.assertTrue(pagina.get_by_role("button", name="Sim").is_visible())
#         finally:
#             sessao.__exit__(None, None, None)
#
#     def _avaliacao(self, configuracoes: Configuracoes | None = None):
#         """Sessão + adaptador já no aviso de tentativa única de uma matrícula nova."""
#         configuracoes = configuracoes or self.configuracoes
#         sessao = SessaoDoNavegador(configuracoes)
#         pagina = self._abrir(sessao)
#         self.addCleanup(sessao.__exit__, None, None, None)
#         curso = PaginasMomentoMagico(pagina, configuracoes)
#         for etapa in (lambda: curso.matricular(Chassi(NOVO)), curso.assistir_video, curso.abrir_avaliacao):
#             resultado = etapa()
#             self.assertIs(resultado.status, StatusDaEtapa.SUCESSO, resultado.mensagem)
#         return pagina, curso
#
#     def _configuracoes_com(self, **alteracoes) -> Configuracoes:
#         """Cópia das configurações com campos do Momento Mágico alterados."""
#         return replace(self.configuracoes,
#                        momento_magico=replace(self.configuracoes.momento_magico, **alteracoes))
#
#     def test_responde_as_duas_perguntas_envia_e_confirma_a_conclusao(self) -> None:
#         pagina, curso = self._avaliacao()
#         self.assertFalse(pagina.evaluate("window.simClicked"))
#         gabarito = self.configuracoes.momento_magico.gabarito
#         self.assertTrue(gabarito.completo)
#         with self.assertLogs(level="INFO") as logs:
#             respondida = curso.responder_avaliacao(gabarito)
#         self.assertIs(respondida.status, StatusDaEtapa.SUCESSO, respondida.mensagem)
#         self.assertIn(P1, respondida.mensagem)  # primeira pergunta identificada pelo texto
#         self.assertIn(P2, respondida.mensagem)  # segunda pergunta identificada pelo texto
#         self.assertEqual(pagina.evaluate("window.answers"), {"1": "SIM", "2": "SIM"})
#         marcadas = [linha for linha in logs.output if "avaliacao.resposta_marcada" in linha]
#         self.assertEqual(len(marcadas), 2)  # uma conferência de seleção por pergunta
#         self.assertFalse(pagina.evaluate("window.submitted"))  # responder não é enviar
#
#         enviada = curso.enviar_avaliacao()
#         self.assertIs(enviada.status, StatusDaEtapa.SUCESSO, enviada.mensagem)
#         self.assertTrue(pagina.evaluate("window.submitted"))  # avaliação finalizada
#
#         with self.assertLogs(level="INFO") as logs:
#             conclusao = curso.verificar_conclusao()
#         self.assertIs(conclusao.status, StatusDaEtapa.SUCESSO, conclusao.mensagem)
#         self.assertIn("atingiu o aproveitamento necessário para aprovação", conclusao.mensagem)
#         # a janela de avaliação do curso foi fechada pelo próprio botão, sem avaliar nem comentar
#         self.assertIn("Janela de avaliação do curso fechada sem avaliar", conclusao.mensagem)
#         self.assertIn("avaliacao.janela_do_curso_fechada", "\n".join(logs.output))
#         self.assertEqual(pagina.locator("#janela").count(), 0)
#         self.assertEqual(pagina.evaluate("window.estrelas"), 0)
#         self.assertEqual(pagina.evaluate("window.outroFechar"), False)
#
#     def _respondida_e_enviada(self, modo_de_envio: str):
#         """Responde as duas perguntas, escolhe como a página reage ao envio e envia."""
#         pagina, curso = self._avaliacao()
#         resultado = curso.responder_avaliacao(self.configuracoes.momento_magico.gabarito)
#         self.assertIs(resultado.status, StatusDaEtapa.SUCESSO, resultado.mensagem)
#         pagina.evaluate(f"window.submitMode = '{modo_de_envio}'")
#         self.assertIs(curso.enviar_avaliacao().status, StatusDaEtapa.SUCESSO)
#         return pagina, curso
#
#     def test_janela_de_avaliacao_antes_da_mensagem_e_fechada_e_a_conclusao_confirmada(self) -> None:
#         pagina, curso = self._respondida_e_enviada("janela_primeiro")
#         conclusao = curso.verificar_conclusao()
#         self.assertIs(conclusao.status, StatusDaEtapa.SUCESSO, conclusao.mensagem)
#         self.assertIn("fechada sem avaliar", conclusao.mensagem)
#         self.assertEqual(pagina.evaluate("window.estrelas"), 0)
#         self.assertEqual(pagina.locator("#comentario").count(), 0)
#
#     def test_sem_janela_de_avaliacao_segue_normalmente(self) -> None:
#         pagina, curso = self._respondida_e_enviada("sem_janela")  # o portal não abre a janela
#         conclusao = curso.verificar_conclusao()
#         self.assertIs(conclusao.status, StatusDaEtapa.SUCESSO, conclusao.mensagem)
#         self.assertIn("Janela de avaliação do curso não apareceu", conclusao.mensagem)
#
#     def test_janela_de_avaliacao_sozinha_nao_e_conclusao(self) -> None:
#         pagina, curso = self._respondida_e_enviada("somente_janela")
#         conclusao = curso.verificar_conclusao()
#         self.assertIs(conclusao.status, StatusDaEtapa.FALHA, conclusao.mensagem)
#         self.assertIn("A tela de resultado ('Finalizada em' e 'Nota') não apareceu", conclusao.mensagem)
#         self.assertEqual(pagina.evaluate("window.estrelas"), 0)
#
#     def test_aproveitamento_100_sozinho_nao_e_conclusao(self) -> None:
#         """O indicador "Aproveitamento: 100,00%" não foi validado no portal real."""
#         pagina, curso = self._respondida_e_enviada("somente_percentual")
#         conclusao = curso.verificar_conclusao()
#         self.assertEqual(pagina.locator("#pct").inner_text(), "100,00%")
#         self.assertIs(conclusao.status, StatusDaEtapa.FALHA, conclusao.mensagem)
#
#     def test_alternativa_que_nao_fica_selecionada_e_falha_e_nada_e_enviado(self) -> None:
#         pagina, curso = self._avaliacao()
#         pagina.evaluate("window.selectionMode = 'ignorar'")
#         resultado = curso.responder_avaliacao(self.configuracoes.momento_magico.gabarito)
#         self.assertIs(resultado.status, StatusDaEtapa.FALHA, resultado.mensagem)
#         self.assertIn("não ficou selecionada", resultado.mensagem)
#         self.assertEqual(pagina.evaluate("window.answers"), {})
#         envio = curso.enviar_avaliacao()  # o caso de uso não chamaria; o adaptador também recusa
#         self.assertIs(envio.status, StatusDaEtapa.FALHA, envio.mensagem)
#         self.assertFalse(pagina.evaluate("window.submitted"))
#
#     def test_alternativa_sem_como_conferir_a_selecao_e_falha(self) -> None:
#         pagina, curso = self._avaliacao()
#         pagina.evaluate("window.selectionMode = 'sem_radio'")
#         resultado = curso.responder_avaliacao(self.configuracoes.momento_magico.gabarito)
#         self.assertIs(resultado.status, StatusDaEtapa.FALHA, resultado.mensagem)
#         self.assertIn("não foi possível conferir", resultado.mensagem)
#         self.assertFalse(pagina.evaluate("window.submitted"))
#
#     def test_pergunta_desconhecida_na_tela_bloqueia_e_nada_e_enviado(self) -> None:
#         pagina, curso = self._avaliacao()
#         pagina.evaluate("window.QUESTIONS[2] = 'Pergunta nova que ninguém validou.'")
#         resultado = curso.responder_avaliacao(self.configuracoes.momento_magico.gabarito)
#         self.assertIs(resultado.status, StatusDaEtapa.BLOQUEADO, resultado.mensagem)
#         self.assertIn("A pergunta 2", resultado.mensagem)
#         self.assertEqual(pagina.evaluate("window.answers"), {"1": "SIM"})
#         self.assertIs(curso.enviar_avaliacao().status, StatusDaEtapa.FALHA)  # não envia incompleta
#         self.assertFalse(pagina.evaluate("window.submitted"))
#
#     def test_envio_sem_responder_nao_clica_em_finalizar(self) -> None:
#         pagina, curso = self._avaliacao()
#         resultado = curso.enviar_avaliacao()
#         self.assertIs(resultado.status, StatusDaEtapa.FALHA, resultado.mensagem)
#         self.assertIn("não foi clicado", resultado.mensagem)
#         self.assertFalse(pagina.evaluate("window.submitted"))
#
#     def test_pergunta_fora_do_gabarito_bloqueia_e_nada_e_enviado(self) -> None:
#         configuracoes = self._configuracoes_com(respostas=((P1, "SIM"),))  # pergunta 2 não validada
#         pagina, curso = self._avaliacao(configuracoes)
#         gabarito = configuracoes.momento_magico.gabarito
#         self.assertFalse(gabarito.completo)
#         resultado = curso.responder_avaliacao(gabarito)
#         self.assertIs(resultado.status, StatusDaEtapa.BLOQUEADO, resultado.mensagem)
#         self.assertIn("A pergunta 2", resultado.mensagem)
#         self.assertEqual(pagina.evaluate("window.answers"), {"1": "SIM"})
#         self.assertFalse(pagina.evaluate("window.submitted"))
#
#     def test_envio_recusado_e_falha(self) -> None:
#         pagina, curso = self._avaliacao()
#         curso.responder_avaliacao(self.configuracoes.momento_magico.gabarito)
#         pagina.evaluate("window.submitMode = 'reject'")
#         resultado = curso.enviar_avaliacao()
#         self.assertIs(resultado.status, StatusDaEtapa.FALHA, resultado.mensagem)
#         self.assertIn(RECUSA, resultado.mensagem)
#         self.assertFalse(pagina.evaluate("window.submitted"))
#
#     def test_dialogo_nativo_de_confirmacao_e_recusado_e_nao_aceito(self) -> None:
#         pagina, curso = self._avaliacao()
#         curso.responder_avaliacao(self.configuracoes.momento_magico.gabarito)
#         pagina.evaluate("window.submitMode = 'confirm'")
#         with self.assertLogs(level="INFO"):
#             enviada = curso.enviar_avaliacao()
#             conclusao = curso.verificar_conclusao()
#         self.assertFalse(pagina.evaluate("window.submitted"))
#         status = {enviada.status, conclusao.status}
#         self.assertIn(StatusDaEtapa.FALHA, status)
#         self.assertNotIn(StatusDaEtapa.ERRO, status)
#         self.assertIn("Deseja finalizar a avaliação?", enviada.mensagem + conclusao.mensagem)
#
#     def test_tempo_esgotado_apos_o_envio_e_falha_e_nao_sucesso(self) -> None:
#         pagina, curso = self._avaliacao()
#         curso.responder_avaliacao(self.configuracoes.momento_magico.gabarito)
#         pagina.evaluate("window.submitMode = 'silent'")
#         self.assertIs(curso.enviar_avaliacao().status, StatusDaEtapa.SUCESSO)
#         resultado = curso.verificar_conclusao()
#         self.assertTrue(pagina.evaluate("window.submitted"))
#         self.assertIs(resultado.status, StatusDaEtapa.FALHA, resultado.mensagem)
#         self.assertIn("não apareceu em 2s depois da finalização", resultado.mensagem)
#
#     def _matricular(self, chassi: str):
#         """Abre uma sessão nova só para matricular o chassi e devolve o resultado."""
#         sessao = self._sessao()
#         pagina = self._abrir(sessao)
#         try:
#             return PaginasMomentoMagico(pagina, self.configuracoes).matricular(Chassi(chassi))
#         finally:
#             sessao.__exit__(None, None, None)
#
#     def test_chassi_ja_cadastrado_e_concluido_e_ja_concluido(self) -> None:
#         """Somente quando a página também mostra a conclusão (página inventada, veja o topo do módulo)."""
#         resultado = self._matricular(JA_CONCLUIDO)
#         self.assertIs(resultado.status, StatusDaEtapa.JA_CONCLUIDO, resultado.mensagem)
#         self.assertIn("Número de chassis já cadastrado no curso", resultado.mensagem)
#         self.assertFalse((Path(self._pasta.name) / "screenshots").exists())  # não é falha
#
#     def test_chassi_duplicado_no_momento_magico_e_ja_concluido_direto(self) -> None:
#         """Mensagem de já cadastrado + Curso e Turma "Momento Mágico" + o chassi no campo (tela real)."""
#         pagina, curso = self._curso("nao_matriculado")
#         resultado = curso.matricular(Chassi(JA_CADASTRADO))
#         self.assertIs(resultado.status, StatusDaEtapa.JA_CONCLUIDO, resultado.mensagem)
#         self.assertIn("Número de chassis já cadastrado no curso", resultado.mensagem)
#         self.assertIn("Chassi duplicado", resultado.mensagem)
#         self.assertEqual(pagina.evaluate("window.salvos"), 1)  # não salva de novo
#         self.assertEqual(pagina.evaluate("document.querySelector('#ch').value"), JA_CADASTRADO)  # continua na ficha
#         self.assertNotIn("Consulta do estado real", resultado.mensagem)  # não volta à página inicial
#         self.assertFalse((Path(self._pasta.name) / "screenshots").exists())  # sem print
#
#     def test_cadastrado_sem_o_chassi_no_campo_consulta_o_curso_e_e_falha(self) -> None:
#         """Fora do cenário completo do chassi duplicado, cadastrado não é concluído."""
#         resultado = self._matricular(CADASTRADO_CAMPO_VAZIO)
#         self.assertIs(resultado.status, StatusDaEtapa.FALHA, resultado.mensagem)
#         self.assertIn("não confirmou", resultado.mensagem)
#         self.assertIn("Consulta do estado real", resultado.mensagem)
#         prints = Path(self._pasta.name) / "screenshots"
#         self.assertTrue((prints / "momento_magico_matricula_ja_cadastrado.png").is_file())
#
#     def test_outro_erro_de_matricula_e_falha_com_print(self) -> None:
#         resultado = self._matricular(RECUSADO)
#         self.assertIs(resultado.status, StatusDaEtapa.FALHA)
#         self.assertIn("Chassi não pertence à concessionária", resultado.mensagem)
#         self.assertTrue((Path(self._pasta.name) / "screenshots" / "momento_magico_matricula.png").is_file())
#
#     def test_lote_pula_o_ja_concluido_e_continua_na_mesma_sessao(self) -> None:
#         class JaAutenticado:  # a página local não tem login; o PortalAcademia é testado à parte
#             def realizar_login(self, credenciais: Credenciais) -> ResultadoDoLogin:
#                 return ResultadoDoLogin(StatusDoLogin.SUCESSO, "página local")
#
#         sessao = self._sessao()
#         pagina = self._abrir(sessao)
#         try:
#             caso_de_uso = CasoDeUsoMomentoMagico(JaAutenticado(), PaginasMomentoMagico(pagina, self.configuracoes),
#                                                  self.configuracoes.momento_magico.gabarito)
#             requisicao = RequisicaoMomentoMagico(Credenciais("u", "p"),
#                                                  (Chassi(JA_CONCLUIDO), Chassi(RECUSADO),
#                                                   Chassi(JA_CADASTRADO), Chassi(NOVO)))
#             with self.assertLogs(level="INFO"):
#                 resposta = caso_de_uso.executar(requisicao)  # sem ninguém no terminal
#             self.assertTrue(pagina.evaluate("window.submitted"))
#             self.assertEqual(pagina.evaluate("window.simCliques"), 1)  # só a avaliação do NOVO
#         finally:
#             sessao.__exit__(None, None, None)
#         self.assertEqual([i.status for i in resposta.itens],
#                          [StatusDaEtapa.JA_CONCLUIDO, StatusDaEtapa.FALHA, StatusDaEtapa.JA_CONCLUIDO,
#                           StatusDaEtapa.SUCESSO])  # o chassi duplicado é JA_CONCLUIDO e o lote avança
#         self.assertIn("Chassi duplicado", resposta.itens[2].mensagem)
#         self.assertEqual(resposta.falhas, 1)
#         self.assertIn("atingiu o aproveitamento necessário para aprovação", resposta.itens[-1].mensagem)
#
#     def test_elemento_ausente_vira_erro_e_nao_excecao(self) -> None:
#         sessao = self._sessao()
#         pagina = self._abrir(sessao)
#         try:
#             resultado = PaginasMomentoMagico(pagina, self.configuracoes).abrir_avaliacao()  # sem vídeo na tela
#         finally:
#             sessao.__exit__(None, None, None)
#         self.assertIs(resultado.status, StatusDaEtapa.ERRO)
#         self.assertIn("Tempo esgotado", resultado.mensagem)
#
#
#     # --- matrícula nova ou retomada do curso (situação lida na página inicial) --------------------
#
#     def _curso(self, estado: str, posicao: int = 0, configuracoes: Configuracoes | None = None, **pagina_local):
#         """Sessão + adaptador na página inicial simulada; o navegador fecha no fim do teste.
#
#         Parâmetros:
#             estado, posicao: situação simulada (veja _abrir).
#             configuracoes: configurações a usar (padrão: as do setUp).
#             pagina_local: video, portal ou atividade (veja _abrir).
#         """
#         configuracoes = configuracoes or self.configuracoes
#         sessao = SessaoDoNavegador(configuracoes)
#         pagina = self._abrir(sessao, estado, posicao, **pagina_local)
#         self.addCleanup(sessao.__exit__, None, None, None)
#         return pagina, PaginasMomentoMagico(pagina, configuracoes)
#
#     def test_curso_em_andamento_clica_em_continuar_estudando_e_nao_matricula_de_novo(self) -> None:
#         pagina, curso = self._curso("em_andamento")
#         resultado = curso.matricular(Chassi(NOVO))
#         self.assertIs(resultado.status, StatusDaEtapa.SUCESSO, resultado.mensagem)
#         self.assertIn("sem nova matrícula", resultado.mensagem)
#         self.assertTrue(pagina.evaluate("window.continuarClicado"))
#         self.assertFalse(pagina.evaluate("window.matriculaIniciada"))  # nem catálogo, nem ficha
#         self.assertEqual(pagina.locator("#ch").count(), 0)
#
#     def test_curso_nao_matriculado_clica_no_clique_aqui_da_mensagem(self) -> None:
#         pagina, curso = self._curso("nao_matriculado")
#         resultado = curso.matricular(Chassi(NOVO))
#         self.assertIs(resultado.status, StatusDaEtapa.SUCESSO, resultado.mensagem)
#         self.assertTrue(pagina.evaluate("window.matriculaIniciada"))
#         self.assertFalse(pagina.evaluate("window.rodapeClicado"))  # só o link da mensagem
#         self.assertFalse(pagina.evaluate("window.continuarClicado"))
#
#     def test_player_com_posicao_salva_volta_a_00_00_e_reproduz_inteiro(self) -> None:
#         pagina, curso = self._curso("em_andamento", posicao=120)
#         self.assertIs(curso.matricular(Chassi(NOVO)).status, StatusDaEtapa.SUCESSO)
#         with self.assertLogs(level="INFO") as logs:
#             video = curso.assistir_video()
#         self.assertIs(video.status, StatusDaEtapa.SUCESSO, video.mensagem)
#         self.assertIn("do início (00:00) ao fim em 1.5x", video.mensagem)
#         saida = "\n".join(logs.output)
#         self.assertIn("posicao_anterior_s=120", saida)
#         self.assertEqual(pagina.evaluate("window.posicoesPedidas"), [0])  # só a volta ao início, nenhum salto
#         self.assertEqual(pagina.evaluate("window.inicioDaReproducao"), 0)
#         self.assertEqual(pagina.evaluate("window.rateUsed"), 1.5)
#         self.assertTrue(pagina.evaluate("window.atividadeConcluida"))  # o portal simulado registrou
#
#     def test_player_com_ended_true_e_atividade_pendente_reproduz_de_novo(self) -> None:
#         pagina, curso = self._curso("em_andamento_video_concluido")
#         self.assertIs(curso.matricular(Chassi(NOVO)).status, StatusDaEtapa.SUCESSO)
#         video = curso.assistir_video()
#         self.assertIs(video.status, StatusDaEtapa.SUCESSO, video.mensagem)
#         self.assertTrue(pagina.evaluate("window.playChamado"))  # ended=true não dispensa a reprodução
#         self.assertEqual(pagina.evaluate("window.inicioDaReproducao"), 0)
#         for etapa in (curso.abrir_avaliacao,
#                       lambda: curso.responder_avaliacao(self.configuracoes.momento_magico.gabarito),
#                       curso.enviar_avaliacao):
#             resultado = etapa()
#             self.assertIs(resultado.status, StatusDaEtapa.SUCESSO, resultado.mensagem)
#         conclusao = curso.verificar_conclusao()
#         self.assertIs(conclusao.status, StatusDaEtapa.SUCESSO, conclusao.mensagem)
#         self.assertTrue(pagina.evaluate("window.submitted"))
#
#     def test_curso_em_andamento_com_video_pendente_libera_a_avaliacao(self) -> None:
#         pagina, curso = self._curso("em_andamento")
#         self.assertIs(curso.matricular(Chassi(NOVO)).status, StatusDaEtapa.SUCESSO)
#         self.assertFalse(pagina.evaluate("window.atividadeConcluida"))
#         self.assertIs(curso.assistir_video().status, StatusDaEtapa.SUCESSO)
#         avaliacao = curso.abrir_avaliacao()
#         self.assertIs(avaliacao.status, StatusDaEtapa.SUCESSO, avaliacao.mensagem)
#         self.assertFalse(pagina.evaluate("window.simClicked"))  # tentativa única não iniciada
#
#     def test_reproducao_com_trecho_pulado_nao_conta_como_assistida(self) -> None:
#         pagina, curso = self._curso("em_andamento", video="salta")
#         curso.matricular(Chassi(NOVO))
#         video = curso.assistir_video()
#         self.assertIs(video.status, StatusDaEtapa.FALHA, video.mensagem)
#         self.assertIn("não cobre o vídeo inteiro", video.mensagem)
#         self.assertTrue(pagina.evaluate("document.querySelector('video').ended"))  # ended=true, e mesmo assim FALHA
#         self.assertFalse(pagina.evaluate("window.atividadeConcluida"))
#
#     def test_player_que_nao_volta_ao_inicio_e_falha_sem_reproduzir(self) -> None:
#         pagina, curso = self._curso("em_andamento", posicao=120, video="sem_retrocesso")
#         curso.matricular(Chassi(NOVO))
#         video = curso.assistir_video()
#         self.assertIs(video.status, StatusDaEtapa.FALHA, video.mensagem)
#         self.assertIn("não voltou ao início", video.mensagem)
#         self.assertFalse(pagina.evaluate("window.playChamado"))
#
#     def test_falha_do_player_ao_reproduzir_e_erro(self) -> None:
#         _, curso = self._curso("em_andamento", video="falha")
#         curso.matricular(Chassi(NOVO))
#         video = curso.assistir_video()
#         self.assertIs(video.status, StatusDaEtapa.ERRO, video.mensagem)
#         self.assertIn("falha de rede", video.mensagem)
#
#     def test_portal_que_diz_nao_assistiu_ate_o_final_e_falha(self) -> None:
#         # o portal simulado precisa de 20s para registrar; o bot espera 0,6s e fecha antes
#         pagina, curso = self._curso("em_andamento", registro_ms=20_000)
#         curso.matricular(Chassi(NOVO))
#         video = curso.assistir_video()
#         self.assertIs(video.status, StatusDaEtapa.FALHA, video.mensagem)
#         self.assertIn("Você não assistiu o vídeo até o final", video.mensagem)
#         self.assertFalse(pagina.evaluate("window.atividadeConcluida"))
#
#     def test_recusa_do_portal_em_dialogo_nativo_e_falha(self) -> None:
#         _, curso = self._curso("em_andamento", portal="dialogo", registro_ms=20_000)
#         curso.matricular(Chassi(NOVO))
#         with self.assertLogs(level="INFO") as logs:
#             video = curso.assistir_video()
#         self.assertIs(video.status, StatusDaEtapa.FALHA, video.mensagem)
#         self.assertIn("Você não assistiu o vídeo até o final", video.mensagem)
#         self.assertIn("dialogo_recusado", "\n".join(logs.output))
#
#     def test_espera_o_registro_do_portal_antes_de_fechar_o_player(self) -> None:
#         # o portal simulado exige 2,5s depois do fim; o bot detecta o fim em até 2s e espera 3s
#         configuracoes = self._configuracoes_com(espera_registro_video_ms=3_000)
#         pagina, curso = self._curso("em_andamento", configuracoes=configuracoes, registro_ms=2_500)
#         curso.matricular(Chassi(NOVO))
#         self.assertIs(curso.assistir_video().status, StatusDaEtapa.SUCESSO)
#         self.assertTrue(pagina.evaluate("window.atividadeConcluida"))
#
#     def test_portal_que_nao_libera_a_sequencia_impede_a_avaliacao(self) -> None:
#         pagina, curso = self._curso("em_andamento", portal="nao_libera")
#         curso.matricular(Chassi(NOVO))
#         self.assertIs(curso.assistir_video().status, StatusDaEtapa.SUCESSO)  # nenhuma recusa visível
#         avaliacao = curso.abrir_avaliacao()
#         self.assertIs(avaliacao.status, StatusDaEtapa.FALHA, avaliacao.mensagem)
#         self.assertIn("Sequência obrigatória não realizada", avaliacao.mensagem)
#         self.assertIn("A avaliação não foi iniciada", avaliacao.mensagem)
#         self.assertFalse(pagina.evaluate("window.simClicked"))
#         self.assertEqual(pagina.get_by_text("apenas uma tentativa").count(), 0)
#
#     def test_sequencia_bloqueada_interrompe_o_chassi_antes_do_vendedor(self) -> None:
#         class JaAutenticado:
#             def realizar_login(self, credenciais: Credenciais) -> ResultadoDoLogin:
#                 return ResultadoDoLogin(StatusDoLogin.SUCESSO, "página local")
#
#         class VendedorQueNaoPodeSerChamado:
#             def responder_manualmente(self, chassi):
#                 raise AssertionError("a avaliação não pode ser iniciada com a sequência bloqueada")
#
#         pagina, curso = self._curso("em_andamento", portal="nao_libera")
#         caso_de_uso = CasoDeUsoMomentoMagico(JaAutenticado(), curso, self.configuracoes.momento_magico.gabarito)
#         with self.assertLogs(level="INFO"):
#             resposta = caso_de_uso.executar(RequisicaoMomentoMagico(Credenciais("u", "p"), (Chassi(NOVO),)),
#                                             vendedor=VendedorQueNaoPodeSerChamado())
#         item = resposta.itens[0]
#         self.assertIs(item.status, StatusDaEtapa.FALHA, item.mensagem)
#         self.assertIs(item.etapa, EtapaMomentoMagico.ABERTURA_DA_AVALIACAO)
#         self.assertFalse(pagina.evaluate("window.simClicked"))
#
#     def test_atividade_concluida_no_portal_nao_reproduz_o_video(self) -> None:
#         """Indicador configurado só neste teste: nenhum foi validado no portal real."""
#         configuracoes = self._configuracoes_com(indicadores_video_concluido=("Concluído",))
#         pagina, curso = self._curso("em_andamento", configuracoes=configuracoes, atividade="concluida")
#         curso.matricular(Chassi(NOVO))
#         video = curso.assistir_video()
#         self.assertIs(video.status, StatusDaEtapa.SUCESSO, video.mensagem)
#         self.assertIn("já mostra a atividade do vídeo concluída", video.mensagem)
#         self.assertFalse(pagina.evaluate("window.playChamado"))
#
#     def test_sem_indicador_validado_o_video_e_sempre_reproduzido(self) -> None:
#         pagina, curso = self._curso("em_andamento", atividade="concluida")  # indicador padrão: nenhum
#         curso.matricular(Chassi(NOVO))
#         self.assertIs(curso.assistir_video().status, StatusDaEtapa.SUCESSO)
#         self.assertTrue(pagina.evaluate("window.playChamado"))
#
#     def test_curso_retomado_que_ja_mostra_a_conclusao_e_ja_concluido(self) -> None:
#         pagina, curso = self._curso("em_andamento_concluido")
#         resultado = curso.matricular(Chassi(NOVO))
#         self.assertIs(resultado.status, StatusDaEtapa.JA_CONCLUIDO, resultado.mensagem)
#         self.assertIn("já mostra a conclusão", resultado.mensagem)
#         self.assertFalse(pagina.evaluate("window.matriculaIniciada"))
#
#     def _processar(self, estado: str, modo_de_envio: str = "complete", **pagina_local: str):
#         """Executa o caso de uso real para NOVO na situação informada, sem ninguém no terminal.
#
#         Retorna:
#             (página, resposta do caso de uso).
#         """
#         class JaAutenticado:  # a página local não tem login
#             def realizar_login(self, credenciais: Credenciais) -> ResultadoDoLogin:
#                 return ResultadoDoLogin(StatusDoLogin.SUCESSO, "página local")
#
#         pagina, curso = self._curso(estado, **pagina_local)
#         pagina.evaluate(f"window.submitMode = '{modo_de_envio}'")
#         caso_de_uso = CasoDeUsoMomentoMagico(JaAutenticado(), curso, self.configuracoes.momento_magico.gabarito)
#         with self.assertLogs(level="INFO"):
#             resposta = caso_de_uso.executar(RequisicaoMomentoMagico(Credenciais("u", "p"), (Chassi(NOVO),)))
#         return pagina, resposta
#
#     def _conferir_avaliacao_feita(self, estado: str) -> None:
#         """Processa NOVO na situação informada e confere que a avaliação foi respondida e enviada."""
#         pagina, resposta = self._processar(estado)
#         item = resposta.itens[0]
#         self.assertIs(item.status, StatusDaEtapa.SUCESSO, item.mensagem)
#         self.assertEqual(pagina.evaluate("window.simCliques"), 1)  # tentativa iniciada uma única vez
#         self.assertTrue(pagina.evaluate("window.submitted"))
#         self.assertEqual(pagina.evaluate("window.answers"), {"1": "SIM", "2": "SIM"})
#         self.assertIn("atingiu o aproveitamento necessário para aprovação", item.mensagem)
#         self.assertEqual(pagina.evaluate("window.matriculaIniciada"), estado == "nao_matriculado")
#
#     def test_avaliacao_e_obrigatoria_no_curso_nao_matriculado(self) -> None:
#         self._conferir_avaliacao_feita("nao_matriculado")
#
#     def test_avaliacao_e_obrigatoria_no_curso_em_andamento(self) -> None:
#         self._conferir_avaliacao_feita("em_andamento")
#
#     def test_retomada_sem_confirmacao_da_conclusao_nao_e_sucesso(self) -> None:
#         pagina, resposta = self._processar("em_andamento", modo_de_envio="silent")
#         self.assertTrue(pagina.evaluate("window.submitted"))
#         self.assertIs(resposta.itens[0].status, StatusDaEtapa.FALHA, resposta.itens[0].mensagem)
#         self.assertFalse(resposta.sucesso)
#
#     def _conferir_falha_sem_outro_caminho(self, estado: str) -> None:
#         """Na situação informada, a matrícula falha sem clicar em nada."""
#         pagina, curso = self._curso(estado)
#         resultado = curso.matricular(Chassi(NOVO))
#         self.assertIs(resultado.status, StatusDaEtapa.FALHA, resultado.mensagem)
#         self.assertIn("O catálogo não é procurado por outro caminho", resultado.mensagem)
#         self.assertFalse(pagina.evaluate("window.outroCursoClicado"))  # não é o Momento Mágico
#         self.assertFalse(pagina.evaluate("window.matriculaIniciada"))
#
#     def test_pagina_inicial_sem_nenhuma_das_situacoes_e_falha(self) -> None:
#         self._conferir_falha_sem_outro_caminho("vazio")
#
#     def test_outro_curso_em_andamento_nao_e_retomado_e_e_falha(self) -> None:
#         self._conferir_falha_sem_outro_caminho("outro_curso_em_andamento")
#
#     def test_verificacao_de_seguranca_na_pagina_inicial_e_bloqueado(self) -> None:
#         _, curso = self._curso("captcha")
#         resultado = curso.matricular(Chassi(NOVO))
#         self.assertIs(resultado.status, StatusDaEtapa.BLOQUEADO, resultado.mensagem)
#
#     def test_curso_que_nao_abre_depois_de_continuar_estudando_e_falha(self) -> None:
#         pagina, curso = self._curso("continuar_quebrado")
#         resultado = curso.matricular(Chassi(NOVO))
#         self.assertIs(resultado.status, StatusDaEtapa.FALHA, resultado.mensagem)
#         self.assertIn("não abriu", resultado.mensagem)
#         self.assertTrue(pagina.evaluate("window.continuarClicado"))
#
#     def test_video_que_nao_termina_no_prazo_e_erro(self) -> None:
#         configuracoes = self._configuracoes_com(tempo_limite_video_ms=500)
#         sessao = SessaoDoNavegador(configuracoes)
#         pagina = self._abrir(sessao, "em_andamento", video="travado")
#         self.addCleanup(sessao.__exit__, None, None, None)
#         curso = PaginasMomentoMagico(pagina, configuracoes)
#         self.assertIs(curso.matricular(Chassi(NOVO)).status, StatusDaEtapa.SUCESSO)
#         resultado = curso.assistir_video()
#         self.assertIs(resultado.status, StatusDaEtapa.ERRO, resultado.mensagem)
#         self.assertIn("Tempo esgotado", resultado.mensagem)
#
#     # --- avaliação automática: o "Sim" que inicia a tentativa não é a resposta "SIM" -------------
#
#     def test_sim_de_inicio_e_clicado_uma_vez_e_as_respostas_sao_as_do_gabarito(self) -> None:
#         pagina, curso = self._avaliacao()
#         resultado = curso.responder_avaliacao(self.configuracoes.momento_magico.gabarito)
#         self.assertIs(resultado.status, StatusDaEtapa.SUCESSO, resultado.mensagem)
#         self.assertEqual(pagina.evaluate("window.simCliques"), 1)
#         self.assertEqual(pagina.evaluate("window.answers"), {"1": "SIM", "2": "SIM"})  # alternativas, não o botão
#
#     def test_tentativa_unica_nao_e_iniciada_duas_vezes(self) -> None:
#         pagina, curso = self._avaliacao()
#         primeira = curso.responder_avaliacao(self.configuracoes.momento_magico.gabarito)
#         self.assertIs(primeira.status, StatusDaEtapa.SUCESSO, primeira.mensagem)
#         segunda = curso.responder_avaliacao(self.configuracoes.momento_magico.gabarito)
#         self.assertIs(segunda.status, StatusDaEtapa.FALHA, segunda.mensagem)
#         self.assertIn("já foi iniciada", segunda.mensagem)
#         self.assertEqual(pagina.evaluate("window.simCliques"), 1)
#
#     def test_sem_aviso_de_tentativa_unica_o_sim_nao_e_clicado(self) -> None:
#         pagina, curso = self._curso("em_andamento")
#         curso.matricular(Chassi(NOVO))  # ainda na sala de aula, sem aviso na tela
#         resultado = curso.responder_avaliacao(self.configuracoes.momento_magico.gabarito)
#         # Estado D: a avaliação não foi identificada, então nada é clicado por suposição
#         self.assertIs(resultado.status, StatusDaEtapa.BLOQUEADO, resultado.mensagem)
#         self.assertIn("nada foi clicado", resultado.mensagem)
#         self.assertEqual(pagina.evaluate("window.simCliques"), 0)
#
#     # --- lote: bloqueios de segurança e sessão perdida -------------------------------------------
#
#     def test_access_denied_na_pagina_inicial_e_bloqueado(self) -> None:
#         _, curso = self._curso("access_denied")
#         resultado = curso.matricular(Chassi(NOVO))
#         self.assertIs(resultado.status, StatusDaEtapa.BLOQUEADO, resultado.mensagem)
#         self.assertIn("access denied", resultado.mensagem)
#
#     def test_sessao_perdida_na_pagina_inicial_e_bloqueado_sem_esperar(self) -> None:
#         pagina, curso = self._curso("sessao_expirada")
#         inicio = time.monotonic()
#         resultado = curso.matricular(Chassi(NOVO))
#         self.assertIs(resultado.status, StatusDaEtapa.BLOQUEADO, resultado.mensagem)
#         self.assertIn("sessão autenticada foi perdida", resultado.mensagem)
#         self.assertLess(time.monotonic() - inicio, 5)  # não espera a página inicial que não vem
#         self.assertFalse(pagina.evaluate("window.matriculaIniciada"))
#
#     def test_sessao_perdida_no_meio_da_etapa_vira_bloqueado(self) -> None:
#         _, curso = self._curso("continuar_pede_login")
#         resultado = curso.matricular(Chassi(NOVO))
#         self.assertIs(resultado.status, StatusDaEtapa.BLOQUEADO, resultado.mensagem)
#         self.assertIn("sessão autenticada foi perdida", resultado.mensagem)
#
#     def test_lote_para_quando_a_sessao_e_perdida(self) -> None:
#         class JaAutenticado:
#             def realizar_login(self, credenciais: Credenciais) -> ResultadoDoLogin:
#                 return ResultadoDoLogin(StatusDoLogin.SUCESSO, "página local")
#
#         pagina, curso = self._curso("sessao_expirada")
#         caso_de_uso = CasoDeUsoMomentoMagico(JaAutenticado(), curso, self.configuracoes.momento_magico.gabarito)
#         with self.assertLogs(level="INFO"):
#             resposta = caso_de_uso.executar(RequisicaoMomentoMagico(Credenciais("u", "p"),
#                                                                     (Chassi(NOVO), Chassi(JA_CADASTRADO))))
#         self.assertEqual([i.status for i in resposta.itens], [StatusDaEtapa.BLOQUEADO])
#         self.assertEqual(resposta.nao_processados, (JA_CADASTRADO,))
#
#     # --- velocidade do vídeo (1.5x) ---------------------------------------------------------
#
#     def test_video_e_reproduzido_inteiro_em_1_5x(self) -> None:
#         pagina, curso = self._curso("em_andamento")
#         self.assertIs(curso.matricular(Chassi(NOVO)).status, StatusDaEtapa.SUCESSO)
#         with self.assertLogs(level="INFO") as logs:
#             video = curso.assistir_video()
#         self.assertIs(video.status, StatusDaEtapa.SUCESSO, video.mensagem)
#         self.assertIn("ao fim em 1.5x", video.mensagem)
#         self.assertEqual(set(pagina.evaluate("window.velocidadesUsadas")), {1.5})  # do começo ao fim
#         self.assertEqual(pagina.evaluate("window.inicioDaReproducao"), 0)
#         self.assertIn("velocidade_reposta=0", "\n".join(logs.output))
#
#     def test_player_que_troca_a_velocidade_no_meio_volta_a_1_5x(self) -> None:
#         pagina, curso = self._curso("em_andamento", video="troca_velocidade")
#         self.assertIs(curso.matricular(Chassi(NOVO)).status, StatusDaEtapa.SUCESSO)
#         with self.assertLogs(level="INFO") as logs:
#             video = curso.assistir_video()
#         self.assertIs(video.status, StatusDaEtapa.SUCESSO, video.mensagem)
#         self.assertTrue(pagina.evaluate("window.velocidadeTrocada"))
#         self.assertEqual(pagina.evaluate("window.velocidadesUsadas")[-1], 1.5)  # reposta antes do fim
#         self.assertIn("velocidade_reposta=1", "\n".join(logs.output))
#         self.assertEqual(pagina.evaluate("window.posicoesPedidas"), [])  # nenhum salto na posição
#
#     def test_player_que_recusa_1_5x_e_falha_sem_reproduzir(self) -> None:
#         pagina, curso = self._curso("em_andamento", video="sem_velocidade")
#         self.assertIs(curso.matricular(Chassi(NOVO)).status, StatusDaEtapa.SUCESSO)
#         video = curso.assistir_video()
#         self.assertIs(video.status, StatusDaEtapa.FALHA, video.mensagem)
#         self.assertIn("não aceitou a velocidade 1.5x", video.mensagem)
#         self.assertFalse(pagina.evaluate("window.atividadeConcluida"))
#
#     def test_retomada_reproduz_de_novo_em_1_5x_e_so_avanca_quando_o_portal_libera(self) -> None:
#         """Chassi já matriculado e em andamento: Continuar estudando, vídeo de novo, avaliação liberada."""
#         pagina, curso = self._curso("em_andamento", posicao=200)
#         matricula = curso.matricular(Chassi(NOVO))
#         self.assertIs(matricula.status, StatusDaEtapa.SUCESSO, matricula.mensagem)
#         self.assertTrue(pagina.evaluate("window.continuarClicado"))
#         self.assertFalse(pagina.evaluate("window.matriculaIniciada"))  # nenhuma nova matrícula
#         with self.assertLogs(level="INFO"):
#             video = curso.assistir_video()
#         self.assertIs(video.status, StatusDaEtapa.SUCESSO, video.mensagem)
#         self.assertEqual(pagina.evaluate("window.inicioDaReproducao"), 0)
#         self.assertEqual(set(pagina.evaluate("window.velocidadesUsadas")), {1.5})
#         with self.assertLogs(level="INFO"):
#             avaliacao = curso.abrir_avaliacao()
#         self.assertIs(avaliacao.status, StatusDaEtapa.SUCESSO, avaliacao.mensagem)
#         self.assertEqual(pagina.evaluate("window.simCliques"), 0)  # abrir não inicia a tentativa
#
#     # --- vídeo recusado pelo portal: janela "Atenção", Não e segunda reprodução em 2x -------------
#
#     def _assistir(self, **pagina_local: str):
#         """Retoma o curso (chassi associado) e assiste ao vídeo; devolve (página, curso, resultado, logs)."""
#         pagina, curso = self._curso("em_andamento", **pagina_local)
#         self.assertIs(curso.matricular(Chassi(NOVO)).status, StatusDaEtapa.SUCESSO)
#         with self.assertLogs(level="INFO") as logs:
#             video = curso.assistir_video()
#         return pagina, curso, video, "\n".join(logs.output)
#
#     def test_video_aceito_em_1_5x_sai_pelo_x_sem_janela(self) -> None:
#         pagina, _, video, _ = self._assistir(portal="modal")
#         self.assertIs(video.status, StatusDaEtapa.SUCESSO, video.mensagem)
#         self.assertIn("ao fim em 1.5x", video.mensagem)
#         self.assertEqual(pagina.evaluate("window.saidaPor"), "x")
#         self.assertEqual(pagina.evaluate("window.janelasNaoConcluido"), 0)
#
#     def test_video_recusado_em_1_5x_responde_nao_e_e_aceito_em_2x(self) -> None:
#         pagina, curso, video, saida = self._assistir(portal="modal", aceite="so_2x")
#         self.assertIs(video.status, StatusDaEtapa.SUCESSO, video.mensagem)
#         self.assertIn("ao fim em 2x", video.mensagem)
#         self.assertIn("1.5x foi recusada antes", video.mensagem)
#         self.assertEqual(pagina.evaluate("window.janelasNaoConcluido"), 1)
#         self.assertEqual(pagina.evaluate("window.naoClicados"), 1)
#         self.assertFalse(pagina.evaluate("window.simSaida"))  # nunca o "Sim" da janela
#         self.assertEqual(pagina.evaluate("window.inicioDaReproducao"), 0)  # a segunda também do 00:00
#         self.assertEqual(pagina.evaluate("window.velocidadesUsadas")[-1], 2)
#         self.assertIn("video.recusado tentativa=1", saida)
#         self.assertIn("video.reiniciado tentativa=2", saida)
#         with self.assertLogs(level="INFO"):
#             self.assertIs(curso.abrir_avaliacao().status, StatusDaEtapa.SUCESSO)  # o portal liberou
#
#     def test_video_recusado_tambem_em_2x_e_falha_sem_terceira_tentativa(self) -> None:
#         pagina, curso, video, _ = self._assistir(portal="modal", aceite="nunca")
#         self.assertIs(video.status, StatusDaEtapa.FALHA, video.mensagem)
#         self.assertIn("recusou as duas reproduções", video.mensagem)
#         self.assertEqual(pagina.evaluate("window.janelasNaoConcluido"), 2)
#         self.assertEqual(pagina.evaluate("window.naoClicados"), 2)
#         self.assertFalse(pagina.evaluate("window.simSaida"))
#         self.assertTrue((Path(self._pasta.name) / "screenshots" / "momento_magico_video.png").is_file())
#         # Retorno à página inicial: navegação completa, sem a janela "Deseja realmente sair desta tela?"
#         curso.voltar_ao_inicio()
#         self.assertEqual(pagina.locator("#continuar").count(), 1)
#         self.assertNotIn("Deseja realmente sair", pagina.inner_text("body"))
#
#     def test_navegar_so_pelo_hash_com_video_pendente_abre_a_janela(self) -> None:
#         """A causa do print de 2026-12-17: voltar ao início mudando só o "#" é navegação interna."""
#         pagina, _, _, _ = self._assistir(portal="modal", aceite="nunca")
#         pagina.evaluate("location.hash = '#/home'")
#         pagina.wait_for_function("() => document.querySelector('#mnc') !== null")
#         self.assertIn("Deseja realmente sair", pagina.inner_text("body"))
#
#     def test_janela_aberta_impede_clicar_no_x_ou_abrir_a_avaliacao(self) -> None:
#         pagina, curso = self._curso("em_andamento", portal="modal", aceite="nunca")
#         curso.matricular(Chassi(NOVO))
#         pagina.evaluate("janelaNaoConcluido(() => {})")  # a janela aberta por cima do player
#         resultado = curso.abrir_avaliacao()
#         self.assertIs(resultado.status, StatusDaEtapa.FALHA, resultado.mensagem)
#         self.assertIn("janela de vídeo não concluído está aberta", resultado.mensagem)
#         self.assertFalse(pagina.evaluate("window.simSaida"))
#         self.assertEqual(pagina.evaluate("window.naoClicados"), 0)
#
#     def test_avanco_pelo_proximo_quando_nao_ha_x(self) -> None:
#         pagina, curso, video, _ = self._assistir(portal="modal", saida="proximo")
#         self.assertIs(video.status, StatusDaEtapa.SUCESSO, video.mensagem)
#         self.assertEqual(pagina.evaluate("window.saidaPor"), "proximo")
#         with self.assertLogs(level="INFO"):
#             avaliacao = curso.abrir_avaliacao()  # o Próximo já levou ao aviso: nada mais é clicado
#         self.assertIs(avaliacao.status, StatusDaEtapa.SUCESSO, avaliacao.mensagem)
#         self.assertIn("apenas uma tentativa", avaliacao.mensagem)
#
#     # --- estados da avaliação --------------------------------------------------------------
#
#     def test_avaliacao_ja_aberta_continua_sem_clicar_no_aviso_nem_remarcar(self) -> None:
#         pagina, curso, video, _ = self._assistir(avaliacao="aberta")
#         pagina.evaluate("window.answers = {1: 'SIM'}")  # a pergunta 1 já respondida antes
#         with self.assertLogs(level="INFO") as logs:
#             avaliacao = curso.abrir_avaliacao()
#             self.assertIs(avaliacao.status, StatusDaEtapa.SUCESSO, avaliacao.mensagem)
#             self.assertIn("já aberta", avaliacao.mensagem)
#             respostas = curso.responder_avaliacao(self.configuracoes.momento_magico.gabarito)
#         self.assertIs(respostas.status, StatusDaEtapa.SUCESSO, respostas.mensagem)
#         self.assertEqual(pagina.evaluate("window.simCliques"), 0)  # nenhuma nova tentativa
#         self.assertEqual(pagina.evaluate("window.answers"), {"1": "SIM", "2": "SIM"})
#         self.assertIn("avaliacao.resposta_ja_marcada", "\n".join(logs.output))
#
#     def test_avaliacao_ja_aprovada_e_ja_concluido_sem_responder(self) -> None:
#         pagina, curso, _, _ = self._assistir(avaliacao="aprovada")
#         with self.assertLogs(level="INFO"):
#             avaliacao = curso.abrir_avaliacao()
#         self.assertIs(avaliacao.status, StatusDaEtapa.JA_CONCLUIDO, avaliacao.mensagem)
#         self.assertEqual(pagina.evaluate("window.simCliques"), 0)
#         self.assertEqual(pagina.evaluate("window.answers"), {})
#
#     # --- finalização, resultado, aprovação e janela do curso --------------------------------
#
#     def test_finalizacao_clica_no_sim_da_janela_avaliacao_finalizar(self) -> None:
#         pagina, resposta = self._processar("em_andamento", finalizar="janela")
#         item = resposta.itens[0]
#         self.assertIs(item.status, StatusDaEtapa.SUCESSO, item.mensagem)
#         self.assertTrue(pagina.evaluate("window.submitted"))
#         self.assertFalse(pagina.evaluate("window.naoFinalizar"))
#         self.assertEqual(pagina.evaluate("window.simCliques"), 1)  # o "Sim" do aviso, uma vez só
#
#     def _lote(self, estado: str, chassis: tuple[str, ...], modo_de_envio: str = "resultado",
#               **pagina_local: str):
#         """Executa o caso de uso real (lote) na página local, sem login; devolve (página, resposta, logs)."""
#         class JaAutenticado:  # a página local não tem login
#             def realizar_login(self, credenciais: Credenciais) -> ResultadoDoLogin:
#                 return ResultadoDoLogin(StatusDoLogin.SUCESSO, "página local")
#
#         pagina, curso = self._curso(estado, **pagina_local)
#         pagina.evaluate(f"window.submitMode = '{modo_de_envio}'")
#         caso_de_uso = CasoDeUsoMomentoMagico(JaAutenticado(), curso, self.configuracoes.momento_magico.gabarito)
#         with self.assertLogs(level="INFO") as logs:
#             resposta = caso_de_uso.executar(RequisicaoMomentoMagico(Credenciais("u", "p"),
#                                                                     tuple(Chassi(c) for c in chassis)))
#         return pagina, resposta, "\n".join(logs.output)
#
#     def test_resultado_x_aprovacao_ok_janela_fechar_e_pagina_inicial(self) -> None:
#         """Fluxo do portal real depois da finalização, até a página inicial do chassi seguinte."""
#         pagina, resposta, saida = self._lote("nao_matriculado", (NOVO, JA_CADASTRADO), finalizar="janela")
#         primeiro = resposta.itens[0]
#         self.assertIs(primeiro.status, StatusDaEtapa.SUCESSO, primeiro.mensagem)
#         self.assertIn("finalizada em 17/12/2026 16:50:57 com nota 10", primeiro.mensagem)
#         self.assertIn("'OK' da aprovação clicado", primeiro.mensagem)
#         self.assertIn("Janela de avaliação do curso fechada sem avaliar", primeiro.mensagem)
#         # ordem das telas, cada uma esperada antes da seguinte
#         eventos = ["avaliacao.resultado data_finalizacao='17/12/2026 16:50:57' nota=10",
#                    "clique alvo=fechar_resultado_da_avaliacao", "avaliacao.resultado_fechado",
#                    "avaliacao.aprovacao ", "clique alvo=ok_aprovacao", "avaliacao.aprovacao_confirmada",
#                    "clique alvo=fechar_janela_avaliacao_do_curso", "pagina_inicial.carregada"]
#         posicoes = [saida.find(e) for e in eventos]
#         self.assertNotIn(-1, posicoes, dict(zip(eventos, posicoes)))
#         self.assertEqual(posicoes, sorted(posicoes))
#         # nada além do necessário foi clicado
#         self.assertFalse(pagina.evaluate("window.anteriorClicado"))
#         self.assertFalse(pagina.evaluate("window.xDoAviso"))
#         self.assertEqual(pagina.evaluate("window.estrelas"), 0)
#         # o chassi seguinte começou na página inicial e seguiu a regra dele (chassi duplicado)
#         self.assertIs(resposta.itens[1].status, StatusDaEtapa.JA_CONCLUIDO, resposta.itens[1].mensagem)
#
#     def test_tela_de_resultado_que_nao_aparece_e_falha_com_estado_e_print(self) -> None:
#         pagina, resposta, saida = self._lote("em_andamento", (NOVO,), modo_de_envio="silent")
#         item = resposta.itens[0]
#         self.assertIs(item.status, StatusDaEtapa.FALHA, item.mensagem)
#         self.assertIn("A tela de resultado ('Finalizada em' e 'Nota') não apareceu", item.mensagem)
#         self.assertIn("Estado atual: nenhuma tela conhecida. URL: file:", item.mensagem)
#         self.assertIn("momento_magico_conclusao.png", item.mensagem)
#         self.assertNotIn("clique alvo=fechar_resultado_da_avaliacao", saida)
#
#     def test_aprovacao_que_nao_aparece_depois_do_resultado_e_falha(self) -> None:
#         pagina, resposta, _ = self._lote("em_andamento", (NOVO,), pos_resultado="nada")
#         item = resposta.itens[0]
#         self.assertIs(item.status, StatusDaEtapa.FALHA, item.mensagem)
#         self.assertIn("tela de resultado foi fechada, mas a mensagem de aprovação não apareceu", item.mensagem)
#         self.assertIn("comprovam só o registro da avaliação", item.mensagem)
#         self.assertIn("Estado atual:", item.mensagem)
#         self.assertIn("#/historico", item.mensagem)
#         self.assertTrue(pagina.evaluate("window.resultadoFechado"))
#         self.assertFalse(pagina.evaluate("window.okAprovacao"))
#
#     def test_sem_janela_de_avaliacao_do_curso_a_conclusao_continua(self) -> None:
#         pagina, resposta, saida = self._lote("em_andamento", (NOVO,), janela_curso="nao")
#         item = resposta.itens[0]
#         self.assertIs(item.status, StatusDaEtapa.SUCESSO, item.mensagem)
#         self.assertIn("'OK' da aprovação clicado", item.mensagem)
#         self.assertIn("Janela de avaliação do curso não apareceu", item.mensagem)
#         self.assertNotIn("fechar_janela_avaliacao_do_curso", saida)
#
#     def test_pagina_inicial_que_nao_carrega_interrompe_o_lote(self) -> None:
#         """Com o OK ambíguo, o portal mostra o "Aviso" de novo ao carregar: o lote para."""
#         pagina, resposta, _ = self._lote("nao_matriculado", (NOVO, JA_CADASTRADO, JA_CONCLUIDO), ok="duplo")
#         primeiro, segundo = resposta.itens
#         self.assertIs(primeiro.status, StatusDaEtapa.SUCESSO, primeiro.mensagem)  # a aprovação foi vista
#         self.assertIn("ambíguo", primeiro.mensagem)
#         self.assertFalse(pagina.evaluate("window.okAprovacao"))  # nenhum dos dois OK foi clicado
#         self.assertIs(segundo.status, StatusDaEtapa.BLOQUEADO, segundo.mensagem)
#         self.assertIn("A página inicial não carregou", segundo.mensagem)
#         self.assertIn("mensagem de aprovação", segundo.mensagem)  # o estado atual da tela
#         self.assertIn("momento_magico_pagina_inicial.png", segundo.mensagem)
#         self.assertEqual(resposta.nao_processados, (JA_CONCLUIDO,))
#         self.assertFalse(pagina.evaluate("window.matriculaIniciada"))  # nada feito no segundo chassi
#
#     # --- janela "Deseja Avaliar ou Comentar sobre o curso?" com o HTML real ------------------
#
#     def test_fechar_real_da_janela_e_clicado_pelo_seletor_especifico(self) -> None:
#         pagina, resposta, saida = self._lote("em_andamento", (NOVO,))
#         item = resposta.itens[0]
#         self.assertIs(item.status, StatusDaEtapa.SUCESSO, item.mensagem)
#         self.assertIn("Janela de avaliação do curso fechada sem avaliar", item.mensagem)
#         self.assertIn("avaliacao.janela_do_curso_botoes", saida)
#         self.assertIn("'página principal': '1 encontrado(s), 1 visível(is)'", saida)
#         self.assertIn("clique alvo=fechar_janela_avaliacao_do_curso contexto='página principal'", saida)
#         self.assertTrue(pagina.evaluate("window.janelaFechada"))
#         self.assertEqual(pagina.locator("#janela").count(), 0)          # a janela sumiu
#         self.assertFalse(pagina.evaluate("window.comentarClicado"))     # nem "Comentar",
#         self.assertEqual(pagina.evaluate("window.estrelas"), 0)         # nem estrelas
#         self.assertNotIn("janela_do_curso_nao_fechada", saida)
#
#     def test_fechar_dentro_de_iframe_e_encontrado_e_clicado(self) -> None:
#         pagina, resposta, saida = self._lote("em_andamento", (NOVO,), janela_curso="iframe")
#         item = resposta.itens[0]
#         self.assertIs(item.status, StatusDaEtapa.SUCESSO, item.mensagem)
#         self.assertIn("Janela de avaliação do curso fechada sem avaliar", item.mensagem)
#         self.assertIn("iframe name='modalAvaliar'", saida)  # contexto registrado no log
#         self.assertTrue(pagina.evaluate("window.janelaFechada"))
#         self.assertFalse(pagina.evaluate("window.comentarClicado"))
#
#     def test_janela_que_nao_fecha_registra_diagnostico_completo_sem_travar(self) -> None:
#         inicio = time.monotonic()
#         pagina, resposta, saida = self._lote("em_andamento", (NOVO,), janela_curso="presa")
#         item = resposta.itens[0]
#         self.assertIs(item.status, StatusDaEtapa.SUCESSO, item.mensagem)  # a aprovação já foi vista
#         self.assertIn("não pôde ser fechada", item.mensagem)
#         self.assertTrue(pagina.evaluate("window.janelaFechada"))           # clicou uma vez (clique normal)
#         diagnosticos = [l for l in saida.splitlines() if ":avaliacao.janela_do_curso_nao_fechada motivo=" in l]
#         self.assertEqual(len(diagnosticos), 1)  # um diagnóstico, sem novas tentativas
#         diagnostico = diagnosticos[0]
#         for parte in ("url=file:", "momento_magico_janela_avaliacao_do_curso.png",  # URL e print
#                       'ng-click="closeModalAvaliarCurso()"',                        # HTML da janela
#                       "erro='TimeoutError: Locator.wait_for", "Call log"):         # exceção completa
#             self.assertIn(parte, diagnostico)
#         self.assertTrue((Path(self._pasta.name) / "screenshots" / "momento_magico_janela_avaliacao_do_curso.png").is_file())
#         self.assertLess(time.monotonic() - inicio, 60)  # antes, cada tentativa esperava 60s
#
#     def test_fechar_desabilitado_nao_e_clicado(self) -> None:
#         pagina, resposta, saida = self._lote("em_andamento", (NOVO,), janela_curso="desabilitado")
#         item = resposta.itens[0]
#         self.assertIs(item.status, StatusDaEtapa.SUCESSO, item.mensagem)
#         self.assertIn("não pôde ser fechada", item.mensagem)
#         self.assertIn("desabilitado; nada foi clicado", saida)
#         self.assertFalse(pagina.evaluate("window.janelaFechada"))
#         self.assertNotIn("clique alvo=fechar_janela_avaliacao_do_curso", saida)
#
#     def test_depois_de_fechar_a_janela_o_lote_volta_ao_inicio_e_segue(self) -> None:
#         """O chassi aprovado não é refeito: o seguinte começa na página inicial."""
#         pagina, resposta, saida = self._lote("nao_matriculado", (NOVO, JA_CADASTRADO))
#         self.assertEqual([i.status for i in resposta.itens], [StatusDaEtapa.SUCESSO, StatusDaEtapa.JA_CONCLUIDO])
#         fechou = saida.find("avaliacao.janela_do_curso_fechada")
#         inicio = saida.find("pagina_inicial.carregada")
#         self.assertTrue(0 <= fechou < inicio, (fechou, inicio))
#         self.assertEqual(saida.count("clique alvo=finalizar_avaliacao"), 1)  # uma avaliação só
#         self.assertEqual(saida.count("clique alvo=topico_video"), 1)         # um vídeo só
#
#     # --- associação entre a matrícula em andamento e o chassi ---------------------------------
#
#     def _conferir_matricula_nao_associada(self, matricula: str) -> None:
#         """Retoma uma matrícula em andamento que não mostra o chassi atual: BLOQUEADO, nada feito."""
#         pagina, curso = self._curso("em_andamento", matricula=matricula)
#         resultado = curso.matricular(Chassi(NOVO))
#         self.assertIs(resultado.status, StatusDaEtapa.BLOQUEADO, resultado.mensagem)
#         self.assertIn("não é possível confirmar que ela pertence a este chassi", resultado.mensagem)
#         self.assertFalse(pagina.evaluate("window.matriculaIniciada"))
#         self.assertFalse(pagina.evaluate("window.playChamado"))  # nada feito no curso
#
#     def test_matricula_em_andamento_sem_chassi_na_tela_e_bloqueado(self) -> None:
#         self._conferir_matricula_nao_associada("nenhum")
#
#     def test_matricula_em_andamento_de_outro_chassi_e_bloqueado(self) -> None:
#         self._conferir_matricula_nao_associada("outro")
#
#     def test_matricula_em_andamento_com_o_chassi_no_card_e_retomada(self) -> None:
#         pagina, curso = self._curso("em_andamento", matricula="card")
#         resultado = curso.matricular(Chassi(NOVO))
#         self.assertIs(resultado.status, StatusDaEtapa.SUCESSO, resultado.mensagem)
#         self.assertIn("aparece no card", resultado.mensagem)
#
#     def test_lote_para_na_matricula_de_outro_chassi(self) -> None:
#         class JaAutenticado:
#             def realizar_login(self, credenciais: Credenciais) -> ResultadoDoLogin:
#                 return ResultadoDoLogin(StatusDoLogin.SUCESSO, "página local")
#
#         pagina, curso = self._curso("em_andamento", matricula="outro")
#         caso_de_uso = CasoDeUsoMomentoMagico(JaAutenticado(), curso, self.configuracoes.momento_magico.gabarito)
#         with self.assertLogs(level="INFO"):
#             resposta = caso_de_uso.executar(RequisicaoMomentoMagico(Credenciais("u", "p"),
#                                                                     (Chassi(NOVO), Chassi(JA_CADASTRADO))))
#         self.assertEqual([i.status for i in resposta.itens], [StatusDaEtapa.BLOQUEADO])
#         self.assertEqual(resposta.nao_processados, (JA_CADASTRADO,))
#
# if __name__ == "__main__":
#     unittest.main()

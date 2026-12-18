# Brasmoto Bots — honda_treinamento

Bot do portal de treinamento Academia de Vendas Honda
(https://www.honda.com.br/academiadevendas). Escopo atual:
- `login`: abre o navegador, abre o portal e faz o login;
- `momento-magico CHASSI [CHASSI ...]`: faz o login uma vez e, para cada chassi, matricula no
  Momento Mágico (ou retoma o curso em andamento), assiste ao vídeo inteiro em 1.5x, abre a avaliação,
  responde pelo gabarito, envia e só considera concluído quando o portal confirma a conclusão. Com
  o gabarito completo, o fluxo é automático: nada é digitado no terminal.

O código deste bot está em português (classes, métodos, variáveis, mensagens, logs e documentação).
Ficam em inglês: `shared/` (comum a todos os bots), os nomes de bibliotecas e APIs externas
(Playwright, Page, Locator...), as variáveis de ambiente (`APP_ENV`, `HONDA_*`, `ENV_FILE`), os
nomes `application*.yml` (convenção do Spring Boot), `main.py` e o prefixo `test_` exigido pelo unittest.

## Arquitetura
Clean Architecture + Portas e Adaptadores (hexagonal). As dependências apontam só para dentro
(`interfaces` → `aplicacao` → `dominio`; `infraestrutura` implementa os contratos de `aplicacao`);
`tests/unit/.../test_arquitetura.py` falha se uma camada importar o que não deve.
O `__init__.py` de cada pacote explica a camada e os conceitos de Python usados nela (com
analogias com Java/Spring Boot); comece por `bots/honda_treinamento/__init__.py`.
```
src/brasmoto_bots/
  bots/honda_treinamento/
    dominio/                   Python puro: sem Playwright, AWS ou YAML
      enumeracoes/             StatusDoLogin, StatusDaEtapa, EtapaMomentoMagico
      objetos_de_valor/        Credenciais (ocultas nos logs), Chassi, Gabarito, ResultadoDoLogin, ResultadoDaEtapa
      excecoes/                ErroDeDominio, CredenciaisInvalidas, ChassiInvalido
      regras.py                CAPTCHA/MFA, erro de login, desfecho da matrícula, perguntas na tela
    aplicacao/
      contratos/entrada/       RealizarLogin, ProcessarMomentoMagico, VendedorPresente (usados pelos pontos de entrada)
      contratos/saida/         PortalDeTreinamento, CursoMomentoMagico (implementados pela infraestrutura)
      dto/requisicoes|respostas/  RequisicaoDeLogin, RespostaDeLogin, RequisicaoMomentoMagico,
                               RespostaMomentoMagico, RespostaDoChassi (todos com id_execucao)
      casos_de_uso/            CasoDeUsoLogin, CasoDeUsoMomentoMagico (uma tarefa com falha nunca lança exceção)
    infraestrutura/
      navegador/               SessaoDoNavegador, FalhaAoAbrirNavegador (Playwright/Chromium)
      portal/                  PortalAcademia (PortalDeTreinamento), PaginasMomentoMagico (CursoMomentoMagico)
    interfaces/cli/            comando_login, comando_momento_magico, VendedorNoTerminal (linha de comando)
    recursos/ + configuracoes.py  configurações por ambiente
    main.py                    raiz de composição: liga os adaptadores aos casos de uso
  shared/                      genérico para qualquer bot (em inglês)
    exceptions/                BrasmotoError, ConfigError
    logging/                   configuração do console, linhas estruturadas `evento chave=valor`
    observability/             id da execução propagado para todas as linhas de log
tests/
  unit/bots/honda_treinamento/         sem navegador, sem rede
  integration/bots/honda_treinamento/  navegador real (página local); portal real é opcional
```

## Instalação (Windows, PowerShell)
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
copy .env.example .env   # depois preencha HONDA_PORTAL_URL, HONDA_USERNAME e HONDA_PASSWORD
```

## Dependencies
Managed with [pip-tools](https://pip-tools.readthedocs.io/). Only the `.in` files are edited by hand;
the `.txt` files are generated, pinned with `==` (transitive dependencies included), and both are
committed to Git.

| File | Purpose |
|------|---------|
| `requirements.in` | direct runtime dependencies (edit this) |
| `requirements.txt` | generated, exact pins — **the only file production needs** |
| `requirements-dev.in` | development tools (`pip-tools`), constrained by `requirements.txt` |
| `requirements-dev.txt` | generated, exact pins for the development tools |

Production (no pip-tools needed):
```
pip install -r requirements.txt
playwright install chromium
```

Development environment (runtime + tools, exactly as pinned):
```
pip install -r requirements.txt -r requirements-dev.txt
pip-sync requirements.txt requirements-dev.txt   # later: also removes packages not listed
```

Recompile after editing a `.in` file (keeps existing pins, adds/removes only what changed):
```
pip-compile --strip-extras requirements.in
pip-compile --strip-extras requirements-dev.in
pip-sync requirements.txt requirements-dev.txt
```

Update dependencies (deliberately, then run the tests):
```
pip-compile --strip-extras --upgrade-package playwright requirements.in   # a single package
pip-compile --strip-extras --upgrade requirements.in                      # everything
pip-compile --strip-extras requirements-dev.in
pip-sync requirements.txt requirements-dev.txt
playwright install chromium   # a new Playwright version needs its matching browser build
```
Always compile `requirements.in` before `requirements-dev.in`, since the latter is constrained by it.

## Configuração (por ambiente)
Arquivos em `src/brasmoto_bots/bots/honda_treinamento/recursos/` (cada um comentado):
- `application.yml` — comum (seletores do login; textos, seletores, vídeo e avaliação do `momento_magico`)
- `application-dev.yml` — Chrome visível, ações em câmera lenta, atraso na digitação
- `application-prod.yml` — Chromium headless, velocidade máxima

`APP_ENV` (no `.env` ou no ambiente, padrão `dev`) escolhe o perfil. Precedência:
variáveis de ambiente > `.env` > `application-<APP_ENV>.yml` > `application.yml`.
Qualquer chave do YAML pode ser sobrescrita por uma variável com o nome do seu caminho
(`navegador.headless` → `NAVEGADOR_HEADLESS`, `automacao.tempo_limite_ms` → `AUTOMACAO_TEMPO_LIMITE_MS`,
`momento_magico.video.tempo_limite_ms` → `MOMENTO_MAGICO_VIDEO_TEMPO_LIMITE_MS`).
Obrigatórias em todo ambiente, somente por variável de ambiente (nunca no YAML): `HONDA_PORTAL_URL`
(configuração comum: `.env` em dev, variável do ambiente em prod) e as credenciais `HONDA_USERNAME`,
`HONDA_PASSWORD` (`.env` em dev, cofre de segredos em prod). Se faltar alguma, o bot para com
`[ERRO DE CONFIGURAÇÃO]`.

Observação: hoje o portal nega acesso a navegadores headless ("Access Denied"), e o perfil `prod`
usa o Chromium do próprio Playwright (`playwright install chromium`).

## Execução
```
$env:PYTHONPATH = "src"
python -m brasmoto_bots.bots.honda_treinamento.main                                    # somente login
python -m brasmoto_bots.bots.honda_treinamento.main momento-magico 9C2XXXXXXXXXXXXXX 9C2YYYYYYYYYYYYYY
```
Momento Mágico: um `login` e, por chassi, `matricula` → `video` → `abertura_da_avaliacao` →
`resposta_da_avaliacao` → `envio_da_avaliacao` → `verificacao_da_conclusao`. O chassi para na
primeira etapa sem sucesso. Resultado por chassi:

| Status | Significado | Lote |
|---|---|---|
| `SUCESSO` | o portal mostrou um indicador de conclusão (`momento_magico.avaliacao.indicadores_de_conclusao`) depois do envio; abrir, responder ou enviar, sozinhos, nunca são sucesso | próximo chassi |
| `JA_CONCLUIDO` | chassi duplicado: "Erro ao salvar ficha: Número de chassis já cadastrado no curso" com "Curso: Momento Mágico", "Turma: Momento Mágico" e o próprio chassi no campo CHASSI (sem salvar de novo, sem consultar a página inicial, sem print); ou já cadastrado com um indicador de conclusão na página; ou curso retomado que já mostra a conclusão. Nada é repetido | próximo chassi, **não é falha** |
| `FALHA` | já cadastrado fora do cenário do chassi duplicado e sem conclusão confirmada (o bot volta à página inicial e consulta o curso antes de classificar), outro erro de matrícula, envio recusado, conclusão não exibida a tempo (print em `screenshots/`) | próximo chassi, falha |
| `ERRO` | falha técnica (tempo esgotado, elemento não encontrado) | próximo chassi, falha |
| `BLOQUEADO` | CAPTCHA/MFA, Access Denied, sessão perdida (o portal volta à tela de login), matrícula em andamento sem o chassi na tela, falha ao voltar à página inicial, estado da avaliação não identificado, pergunta fora do gabarito validado, ou gabarito incompleto sem vendedor presente | o lote para; o restante não é processado |

Lote: os chassis são processados um por vez, na ordem da linha de comando, na mesma sessão. O
resultado de cada chassi aparece no terminal assim que ele termina (`Chassi N (...): STATUS`,
etapa e mensagem); depois que o navegador fecha, aparece o `RESUMO DO LOTE` (total, contagem por
status e não processados). Nada é gravado em arquivo ou banco nesta etapa.

Matrícula ou retomada (a página inicial do portal é a referência; o bot não guarda progresso):
- Momento Mágico em "Cursos em andamento": clica em "Continuar estudando" e não matricula de novo.
  A matrícula existente só é usada se o número do chassi atual aparecer no card do curso ou na
  página do curso aberta; sem isso o chassi é `BLOQUEADO` e nada é feito no curso (o histórico não
  serve de prova: ele não mostra o chassi). Ainda não foi conferido se o portal real mostra o
  chassi nessas telas; se não mostrar, toda retomada para em `BLOQUEADO`. A avaliação continua
  obrigatória. Se o curso retomado já mostrar a conclusão, o chassi é `JA_CONCLUIDO`.
- "Você não está matriculado em nenhum curso": clica no "Clique aqui" dessa mensagem e matricula
  (catálogo, "Saiba mais", "Matricule-se", "Não possuo QR Code"). A presença de "Meu Histórico" só
  vai para o log. Sem "Matricule-se", `FALHA`. Antes de "Salvar", o bot confere o chassi no campo e
  "Curso: Momento Mágico" e "Turma: Momento Mágico"; se algo não conferir, `FALHA` sem salvar.
- Nenhum dos dois: `FALHA` (ou `BLOQUEADO` diante de CAPTCHA/MFA); o catálogo não é procurado por outro caminho.
- Depois de uma interrupção, basta executar de novo com o mesmo chassi.
- Os textos "Cursos em andamento", "Continuar estudando" e a mensagem de não matriculado ainda não
  foram conferidos no portal real.

Vídeo:
- O estado do player (`ended`) nunca prova a conclusão. Enquanto o portal não mostrar a atividade
  concluída (`momento_magico.video.indicadores_concluido`, vazio até ser validado), o vídeo volta a
  00:00 pelo próprio player e é reproduzido inteiro em 1.5x (`momento_magico.video.velocidade`; se o player trocar a velocidade, ela é reposta); os trechos reproduzidos são conferidos.
- Depois do fim, o bot espera `momento_magico.video.espera_registro_ms` e sai do player pelo X (ou
  por "Próximo", se não houver X).
- Se o portal abrir a janela "Atenção" ("Você não assistiu o video até o final... Deseja realmente
  sair desta tela?"), o bot clica em "Não" (nunca em "Sim"), fica no player, volta o vídeo a 00:00
  e reproduz inteiro de novo em 2x (`momento_magico.video.velocidade_segunda_tentativa`). Se a
  janela aparecer de novo, o chassi é `FALHA` com print; não há terceira tentativa. Nenhum outro
  clique é feito com essa janela aberta. Os textos são comparados sem acento ("video" = "vídeo").
- O reinício e a velocidade usam o próprio elemento de vídeo do player (`currentTime = 0`,
  `playbackRate`); os botões visuais do player não são usados porque não foram mapeados.
- Se a avaliação mostrar "Sequência obrigatória não realizada", o chassi termina em `FALHA` e a
  tentativa única não é iniciada.

Avaliação (as perguntas são declarações do vendedor: "Confirmo que visualizei...", "Estou ciente de
que a Honda poderá entrar em contato..."):
- Com `momento_magico.avaliacao.respostas` completo (todas as `quantidade_de_perguntas`), o bot
  clica no "Sim" do aviso de tentativa única (uma vez por chassi) e marca as respostas do gabarito,
  sem nenhuma confirmação no terminal, em navegador visível ou headless.
- Com o gabarito incompleto, o bot nunca inicia a tentativa: o vendedor responde no navegador visível
  e pressiona ENTER; em headless nada é iniciado (`BLOQUEADO`, saída 1).
- As duas perguntas estão validadas (textos exatos do portal, resposta `SIM`). Cada alternativa só
  conta como marcada quando a seleção é conferida na tela; uma pergunta não reconhecida para a
  avaliação (`BLOQUEADO`) e "Finalizar Avaliação" só é clicado com as duas conferidas.
- Clicar em "Finalizar Avaliação" não é conclusão. O indicador é a mensagem do portal "Você já
  navegou por todo o conteúdo e atingiu o aproveitamento necessário para aprovação" (vista em
  prints do portal real). `Aproveitamento: 100,00%` não é usado porque nunca foi validado.
- Depois da finalização, as telas são conduzidas em ordem, cada uma com a própria espera:
  1. tela de resultado ("Finalizada em:" e "Nota:"), esperada por até
     `momento_magico.avaliacao.tela_de_resultado.tempo_espera_ms`; data e nota vão para o log e
     sozinhas não provam a conclusão;
  2. o X dessa tela (o único X no canto superior direito do bloco do resultado; "Anterior" e
     expandir nunca são clicados), e o bot espera a tela sumir;
  3. a mensagem de aprovação (janela "Aviso" na página Histórico), esperada por até
     `tempo_limite_conclusao_ms`;
  4. o "OK" dessa janela, só com a mensagem visível e só dentro dela;
  5. a janela "Deseja Avaliar ou Comentar sobre o curso?", fechada por "Fechar" se aparecer, sem
     estrelas, comentário nem "Comentar" (ela nunca conta como conclusão). O botão é localizado
     pelo HTML real (`button[aria-label="Fechar a modal"][ng-click="closeModalAvaliarCurso()"]`,
     `momento_magico.avaliacao.janela_avaliacao_do_curso.seletor_fechar`), na página e em
     iframes; o clique é o normal do Playwright, só com um botão visível e habilitado, com prazo
     curto. Se a janela não fechar, o log `avaliacao.janela_do_curso_nao_fechada` recebe print,
     URL, HTML da janela e a exceção completa, e o fluxo segue (a aprovação já foi vista).
  Se uma tela esperada não aparecer, o chassi é `FALHA` com o estado atual (telas conhecidas na
  tela), a URL e um print. Se o portal mostrar a aprovação sem a tela de resultado, os passos 1 e 2
  são pulados (log `avaliacao.resultado_nao_exibido`).
- O fluxo completo de resposta, envio e conclusão ainda NÃO foi executado no portal real.
- Diálogos do navegador (`confirm`/`alert`) são recusados, nunca aceitos.

Entre um chassi e outro, o bot volta à página inicial por uma navegação completa (passando por
`about:blank`), porque mudar só o endereço depois do "#" é navegação interna do portal e reabre a
janela "Deseja realmente sair desta tela?". O chassi seguinte só começa quando a página inicial
mostra o curso em andamento ou a mensagem de não matriculado; se ela não carregar (por exemplo, com
a janela "Aviso" da aprovação ainda pendente por cima do Histórico), o lote para (`BLOQUEADO`, com
estado atual, URL e print em `screenshots/momento_magico_pagina_inicial.png`).
Um login com falha ou bloqueado para o lote antes de qualquer chassi. Qualquer chassi inválido na
lista rejeita o lote antes de o navegador abrir; repetidos são processados uma vez. Código de saída
0 quando nenhum chassi falhou (`JA_CONCLUIDO` incluído); caso contrário, 1. O log termina com
`lote.finalizado ... concluidos=N ja_concluidos=N falhas=N nao_processados=N`.
Os chassis devem ser os que o vendedor realmente entregou; o bot não procura nem testa números.
Cada execução recebe um id mostrado em todas as linhas de log, por exemplo
`INFO [35cd45fa9ef5] login.finalizado status=SUCESSO duracao_ms=8123 mensagem='...'`.
Status do login: `SUCESSO`, `FALHA`, `BLOQUEADO` (CAPTCHA/MFA — para e precisa de uma pessoa; sem contorno) ou `ERRO`.
Código de saída: 0 sucesso, 1 falha/bloqueio/erro (inclusive falha ao abrir o navegador), 2 erro de configuração.
Outro arquivo de variáveis pode ser usado com `$env:ENV_FILE`.

## Testes
```
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -t .               # tudo
python -m unittest discover -s tests/unit -t .          # só unitários (rápidos, sem navegador)
python -m unittest discover -s tests/integration -t .   # navegador real em uma página local
$env:CANAL_NAVEGADOR_INTEGRACAO = ""                    # opcional: Chromium do Playwright em vez do Chrome
$env:EXECUTAR_TESTES_PORTAL_REAL = "1"                  # + conferência do portal real (navegador visível,
python -m unittest discover -s tests/integration -t .   #   nunca envia credenciais)
```

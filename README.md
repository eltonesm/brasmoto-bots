# Brasmoto Bots

Plataforma de bots de automação em Python, com API HTTP (FastAPI) e o bot de treinamento do portal Academia de Vendas
Honda, organizada em Clean Architecture e preparada para execução em Docker.

## Índice
1. [Visão geral](#1-visão-geral)
2. [Tecnologias](#2-tecnologias)
3. [Pré-requisitos](#3-pré-requisitos)
4. [Início rápido](#4-início-rápido)
5. [Arquitetura e estrutura do projeto](#5-arquitetura-e-estrutura-do-projeto)
6. [Configuração](#6-configuração)
7. [Execução](#7-execução)
8. [API HTTP](#8-api-http)
9. [Bot Honda (honda_treinamento)](#9-bot-honda-honda_treinamento)
10. [Docker: estado da validação e limitações](#10-docker-estado-da-validação-e-limitações)
11. [Gerenciamento de dependências](#11-gerenciamento-de-dependências)
12. [Testes](#12-testes)
13. [Segurança](#13-segurança)
14. [Fora do escopo atual](#14-fora-do-escopo-atual)

## 1. Visão geral
| Componente | Descrição | Entrada |
|---|---|---|
| **API HTTP** | Ponto de entrada independente dos bots. Expõe o healthcheck e a documentação automática. Não abre navegador, não exige credenciais Honda e não inicia treinamentos. | `python -m brasmoto_bots.api.main` |
| **Bot `honda_treinamento`** | Automação do portal https://www.honda.com.br/academiadevendas: login e curso Momento Mágico (matrícula ou retomada, vídeo, avaliação e verificação da conclusão), para um ou vários chassis. | CLI |

A API (porta 8081) e o backend Java (porta 8080) são independentes e não competem pela porta. Este projeto não acessa
banco de dados.

O código está em português (classes, métodos, variáveis, mensagens e logs). Ficam em inglês: `shared/`, nomes de
bibliotecas e APIs externas, variáveis de ambiente (`APP_ENV`, `HONDA_*`, `ENV_FILE`) e os nomes `application*.yml`.
Os arquivos Python não têm comentários nem docstrings; a documentação fica neste README.

## 2. Tecnologias
| Tecnologia | Uso |
|---|---|
| Python 3.15 | Linguagem (imagem Docker `python:3.15.3-slim-bookworm`) |
| FastAPI 0.168.3 / Uvicorn 0.58.0 | API HTTP e servidor ASGI |
| Playwright 1.66.0 / Chromium | Automação do portal Honda |
| PyYAML / python-dotenv | Configurações em YAML e `.env` de desenvolvimento |
| pip-tools | Dependências fixadas (`requirements.in` → `requirements.txt`) |
| Docker / Docker Compose | Execução em container |

Versões conforme `requirements.txt`.

## 3. Pré-requisitos
- **Local:** Python 3.15 e Git.
- **Docker:** Docker Desktop instalado e em execução (inclui o Docker Compose) e Git.

## 4. Início rápido
Com Docker (desenvolvimento):
```powershell
git clone <url-do-repositorio>
cd brasmoto-bots
copy .env.example .env      # preencha HONDA_PORTAL_URL, HONDA_USERNAME e HONDA_PASSWORD
docker compose -f compose.yml -f compose.dev.yml up -d --build
```
Verifique: `http://localhost:8081/api/v1/health` e `http://localhost:8081/docs`.

Sem Docker, veja [7.1 Execução local](#71-execução-local).

## 5. Arquitetura e estrutura do projeto
Clean Architecture + Portas e Adaptadores (hexagonal). As dependências apontam só para dentro
(`interfaces` → `aplicacao` → `dominio`; `infraestrutura` implementa os contratos de `aplicacao`). A API é uma entrada
separada, sem dependência do domínio dos bots, e `shared/` é genérico para qualquer bot. O teste
`tests/unit/.../test_arquitetura.py` verifica a direção das dependências.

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
    configuracoes.py           configurações do bot (seção bots.honda_treinamento dos YAML de config/)
    main.py                    raiz de composição: liga os adaptadores aos casos de uso
  api/                         entrada HTTP (FastAPI), independente dos bots e da CLI
    aplicacao.py               criar_aplicacao: monta o FastAPI
    controladores/             health_controller (GET /api/v1/health)
    main.py                    inicia o servidor Uvicorn
  shared/                      genérico para qualquer bot (em inglês)
    configuration/             carregador dos YAML de config/ (loader) e configurações globais (application)
    exceptions/                BrasmotoError, ConfigError
    logging/                   configuração do console, linhas estruturadas `evento chave=valor`
    observability/             id da execução propagado para todas as linhas de log
config/                        application.yml, application-dev.yml, application-prod.yml
  bots/honda-treinamento.yml   configurações próprias do bot (um arquivo por bot)
Dockerfile, compose.yml, compose.dev.yml, .dockerignore   execução em container
requirements.in / requirements.txt   dependências diretas e fixadas
tests/
  unit/bots/honda_treinamento/         sem navegador, sem rede
  integration/bots/honda_treinamento/  navegador real (página local); portal real é opcional
```

## 6. Configuração

### 6.1 Arquivos YAML
Ficam em `config/`, na raiz. O carregador os localiza pela raiz do projeto, em qualquer diretório de execução
(`CONFIG_DIR` aponta outra pasta).

| Arquivo | Conteúdo |
|---|---|
| `application.yml` | Somente o global: `aplicacao`, `api` (host `0.0.0.0`, porta `8081`, prefixo `/api/v1`) e `logging` |
| `application-dev.yml` | Desenvolvimento: API em `127.0.0.1`, log `DEBUG`, Chrome visível, ações em câmera lenta |
| `application-prod.yml` | Produção: Chromium headless, velocidade máxima |
| `bots/honda-treinamento.yml` | Tudo do bot Honda: seletores do login e fluxo do `momento_magico` |

O arquivo de um bot só é lido quando o bot é executado; a API sobe só com as configurações globais. Um novo bot ganha
`config/bots/<nome>.yml` (chave `bots.<nome com _>`), carregado com `load_configuration("<nome>")`.

### 6.2 Ambiente, precedência e sobrescrita
- `APP_ENV` (variável de ambiente do processo; padrão `dev`) escolhe o perfil `application-<APP_ENV>.yml`.
- Precedência: variáveis de ambiente > perfil > `bots/<bot>.yml` > `application.yml`, com mesclagem profunda.
- Qualquer chave pode ser sobrescrita por uma variável com o caminho completo dela em maiúsculas, por exemplo
  `API_PORTA`, `LOGGING_NIVEL` e `BOTS_HONDA_TREINAMENTO_NAVEGADOR_HEADLESS`. O valor é convertido para o tipo do
  YAML (texto, inteiro, decimal ou booleano: `true/false`, `1/0`, `yes/no`, `on/off`); valor inválido gera
  `[ERRO DE CONFIGURAÇÃO]`.
- Validações ao carregar: tempos maiores que zero, atrasos e pausas não negativos, velocidades de vídeo maiores que
  zero e `navegador.canal` igual a `chrome` ou `chromium` (vazio usa o Chromium do Playwright).

### 6.3 Variáveis de ambiente e credenciais
| Variável | Obrigatória | Descrição |
|---|---|---|
| `HONDA_PORTAL_URL` | para o bot Honda | URL do portal, sem usuário/senha; `https://` em `prod` |
| `HONDA_USERNAME` | para o bot Honda | Login da Academia |
| `HONDA_PASSWORD` | para o bot Honda | Senha da Academia |
| `APP_ENV` | não | `dev` (padrão) ou `prod` |
| `ENV_FILE` | não | Outro arquivo de variáveis (somente em `dev`) |
| `CONFIG_DIR` | não | Outra pasta de configuração |

- **Desenvolvimento:** copie `.env.example` para `.env` e preencha. O `.env` só é lido quando o ambiente é `dev` e é
  ignorado pelo Git. Um `APP_ENV` escrito dentro do `.env` nunca é usado.
- **Produção:** o `.env` é ignorado; use variáveis de ambiente ou o mecanismo de segredos do ambiente de execução.
- A API não exige as credenciais Honda. Credenciais nunca ficam em YAML, Dockerfile, Compose ou README.

## 7. Execução

### 7.1 Execução local
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
copy .env.example .env
$env:PYTHONPATH = "src"
```
```powershell
python -m brasmoto_bots.api.main                                                        # API em 127.0.0.1:8081 (dev)
python -m brasmoto_bots.bots.honda_treinamento.main                                     # bot Honda: somente login
python -m brasmoto_bots.bots.honda_treinamento.main momento-magico 9C2XXXXXXXXXXXXXX 9C2YYYYYYYYYYYYYY
```

### 7.2 Docker: arquivos
| Arquivo | Responsabilidade |
|---|---|
| `Dockerfile` | Imagem `python:3.15.3-slim-bookworm`: instala `libatomic1`, as dependências de `requirements.txt` e o Chromium do Playwright com as bibliotecas de sistema; copia `src/` e `config/`; roda como usuário `bots` (sem root) e inicia a API com `python -m brasmoto_bots.api.main`. Expõe a porta 8081. |
| `compose.yml` | Serviço `brasmoto-bots` em **produção**: `APP_ENV=prod`, porta `8081:8081`, `restart: unless-stopped`, healthcheck em `/api/v1/health`, logs rotacionados e `HONDA_*` repassadas do ambiente. Sem `env_file`. |
| `compose.dev.yml` | Sobreposição de **desenvolvimento**: `APP_ENV=dev`, `API_HOST=0.0.0.0` (o `127.0.0.1` do perfil dev não seria acessível de fora do container), `env_file: .env` opcional e `restart: "no"`. |
| `.dockerignore` | Mantém fora do build `.git`, `.venv`, `.env` e `.env.*` (exceto `.env.example`), caches, `tests/`, logs e capturas de tela. `src/` e `config/` não são excluídos. |

O `.env` nunca entra na imagem.

### 7.3 Docker: desenvolvimento
```powershell
copy .env.example .env      # a API sobe mesmo sem as credenciais
docker compose -f compose.yml -f compose.dev.yml up -d --build
```
O Docker constrói a imagem (se necessário), cria e inicia o container com `APP_ENV=dev` (`.env` lido pelo Compose) e a
API fica disponível em `http://localhost:8081`.
```powershell
docker compose -f compose.yml -f compose.dev.yml ps
docker compose -f compose.yml -f compose.dev.yml logs -f brasmoto-bots
docker compose -f compose.yml -f compose.dev.yml down
```

### 7.4 Docker: produção
Usa somente `compose.yml`. Defina as credenciais como variáveis de ambiente de quem executa (ou injete-as pelo
orquestrador):
```powershell
$env:HONDA_PORTAL_URL = "https://<url-do-portal>"
$env:HONDA_USERNAME = "<usuario>"
$env:HONDA_PASSWORD = "<senha>"
$env:COMPOSE_DISABLE_ENV_FILE = "true"
docker compose up -d --build
docker compose ps
docker compose logs -f brasmoto-bots
docker compose down
```
`COMPOSE_DISABLE_ENV_FILE=true` continua necessário: o Compose lê automaticamente um `.env` da pasta do projeto (mesmo
usando só `compose.yml`) e o valor entraria no container de produção. `docker compose config` imprime os valores das
variáveis: não compartilhe sua saída.

### 7.5 Imagem e comandos úteis
| Objetivo | Comando |
|---|---|
| Construir a imagem (`brasmoto-bots`) | `docker compose build` |
| Listar imagens | `docker images` |
| Estado e saúde do container | `docker compose ps` |
| Logs em tempo real | `docker compose logs -f brasmoto-bots` |
| Reconstruir e subir | `docker compose up -d --build` |
| Parar e remover o container | `docker compose down` |
| Remover a imagem | `docker rmi brasmoto-bots` |

Em desenvolvimento, acrescente `-f compose.yml -f compose.dev.yml` logo após `docker compose`. A imagem contém Python,
FastAPI, Uvicorn, Playwright e o Chromium (com o Chrome Headless Shell em `/ms-playwright`) e tem cerca de 2 GB.

## 8. API HTTP
Base: `http://localhost:8081`. O prefixo `/api/v1` (`api.prefixo`) vale para os endpoints da aplicação; a documentação
automática fica na raiz.

| Recurso | Método e URL |
|---|---|
| Healthcheck | `GET http://localhost:8081/api/v1/health` → `{"status":"UP","nome":"brasmoto-bots","ambiente":"dev"}` |
| Swagger | `http://localhost:8081/docs` |
| ReDoc | `http://localhost:8081/redoc` |
| OpenAPI | `http://localhost:8081/openapi.json` |

Não há outros endpoints nem autenticação nesta etapa.

## 9. Bot Honda (honda_treinamento)

### 9.1 Escopo
- `login`: abre o navegador, abre o portal e faz o login.
- `momento-magico CHASSI [CHASSI ...]`: faz o login uma vez e, para cada chassi, matricula no Momento Mágico (ou
  retoma o curso em andamento), assiste ao vídeo inteiro em 1.5x, abre a avaliação, responde pelo gabarito, envia e só
  considera concluído quando o portal confirma a conclusão. Com o gabarito completo, nada é digitado no terminal.

### 9.2 Regras do fluxo, status e códigos de saída
Comandos de execução: [7.1](#71-execução-local).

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

## 10. Docker: estado da validação e limitações

| Item | Situação |
|---|---|
| Build da imagem Docker | validado |
| API no container (`/api/v1/health` e healthcheck com 200) | validado com `docker run` |
| Chromium e bibliotecas de sistema na imagem | validado (`ldd` sem bibliotecas faltando); o navegador não foi iniciado |
| `docker compose up` completo | não executado |
| Automação Honda dentro do container | **não validada** |
| Fluxo completo de resposta, envio e conclusão no portal real | **não executado** |

O ambiente do container foi preparado para executar o navegador, mas não há confirmação de que o treinamento Honda
funcione em Docker.

Limitações conhecidas:
- O portal hoje nega navegadores headless ("Access Denied") e o Momento Mágico exige um vendedor diante do navegador
  visível quando o gabarito está incompleto. O perfil `prod` usa Chromium headless.
- O perfil `dev` usa `canal: chrome` (Google Chrome), que a imagem não instala. Para tentar o bot no container seria
  preciso sobrescrever `BOTS_HONDA_TREINAMENTO_NAVEGADOR_CANAL=chromium` e
  `BOTS_HONDA_TREINAMENTO_NAVEGADOR_HEADLESS=true`.
- O `requirements.txt` foi compilado no Windows e não inclui o `uvloop`; no Linux o Uvicorn usa o loop padrão do Python.
- Não há tentativa de contornar CAPTCHA ou MFA: o bot para e precisa de uma pessoa.

## 11. Gerenciamento de dependências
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

## 12. Testes
```
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -t .               # tudo
python -m unittest discover -s tests/unit -t .          # só unitários (rápidos, sem navegador)
python -m unittest discover -s tests/integration -t .   # navegador real em uma página local
$env:CANAL_NAVEGADOR_INTEGRACAO = ""                    # opcional: Chromium do Playwright em vez do Chrome
$env:EXECUTAR_TESTES_PORTAL_REAL = "1"                  # + conferência do portal real (navegador visível,
python -m unittest discover -s tests/integration -t .   #   nunca envia credenciais)
```

## 13. Segurança
- Credenciais só por variável de ambiente (`.env` em desenvolvimento, ignorado pelo Git; segredos do ambiente em
  produção). Nunca em YAML, Dockerfile, Compose, imagem ou README.
- Usuário e senha ficam fora do `repr` dos objetos e dos logs.
- A imagem roda como usuário sem privilégios e o Compose usa `no-new-privileges`.
- Em produção, `HONDA_PORTAL_URL` exige `https://`.
- A API escuta em `0.0.0.0` fora do perfil dev e não tem autenticação nesta etapa; a documentação (`/docs`) fica
  acessível a quem alcançar a porta.

## 14. Fora do escopo atual
Processamento em background e filas, integração HTTP com o backend Java, autenticação da API, novos bots e integração
com o AWS Secrets Manager (a estrutura de configuração por variáveis de ambiente foi mantida para isso).

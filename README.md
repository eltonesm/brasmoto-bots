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
9. [Bot Honda (momento_magico)](#9-bot-honda-momento_magico)
10. [Docker: estado da validação e limitações](#10-docker-estado-da-validação-e-limitações)
11. [Gerenciamento de dependências](#11-gerenciamento-de-dependências)
12. [Testes](#12-testes)
13. [Segurança](#13-segurança)
14. [Fora do escopo atual](#14-fora-do-escopo-atual)

## 1. Visão geral
| Componente | Descrição | Entrada |
|---|---|---|
| **API HTTP** | Healthcheck, documentação automática e o endpoint que recebe do backend Java os lotes de chassis do Momento Mágico. | `python -m brasmoto_bots.api.main` |
| **Bot `momento_magico`** | Automação do portal https://www.honda.com.br/academiadevendas: login e curso Momento Mágico (matrícula ou retomada, vídeo, abertura e acompanhamento da avaliação e verificação da conclusão), para um ou vários chassis. | API (`POST /api/v1/momento-magico/execucoes`) |

A API (porta 8081) e o backend Java (porta 8080) são independentes. Este projeto não acessa banco de dados: recebe os
chassis do backend e devolve o resultado por callback HTTP.

**O bot não responde à avaliação.** As duas perguntas são declarações pessoais do vendedor ("Confirmo que visualizei
todo o conteúdo...", "Estou ciente de que a Honda poderá entrar em contato comigo..."). O vendedor responde e finaliza
a avaliação no navegador visível; o bot apenas acompanha a tela e confere a conclusão.

O código está em português (classes, métodos, variáveis, mensagens e logs). Ficam em inglês: `shared/` (exceto
`shared/modelos`), os nomes de pacote `controller`, `request` e `response`, nomes de bibliotecas e APIs externas,
variáveis de ambiente (`APP_ENV`, `HONDA_*`, `ENV_FILE`) e os nomes `application*.yml`. Os arquivos Python não têm
comentários nem docstrings; a documentação fica neste README.

## 2. Tecnologias
| Tecnologia | Uso |
|---|---|
| Python 3.15 | Linguagem (imagem Docker `python:3.15.3-slim-bookworm`) |
| FastAPI 0.168.3 / Uvicorn 0.58.0 / Pydantic v2 | API HTTP, servidor ASGI e modelos de request e response |
| Playwright 1.66.0 / Chromium | Automação do portal Honda |
| PyYAML / python-dotenv | Configurações em YAML e `.env` de desenvolvimento |
| pip-tools | Dependências fixadas (`requirements.in` → `requirements.txt`) |
| Docker / Docker Compose | Execução em container; Xvfb, fluxbox, x11vnc e noVNC no estágio `visual` |

Versões conforme `requirements.txt`.

## 3. Pré-requisitos
- **Local:** Python 3.15 e Git.
- **Docker:** Docker Desktop instalado e em execução (inclui o Docker Compose) e Git.

## 4. Início rápido
Backend, bot e frontend sobem cada um pelo seu próprio `compose.yml` e conversam pela rede Docker externa
`brasmoto-network` (o bot é `bot:8081` e o backend é `backend:8080`). Os três repositórios ficam lado a lado em
`C:\Projetos de Sistemas`.

### 4.1 Preparação (uma vez)
```powershell
cd "C:\Projetos de Sistemas\brasmoto-bots"
if (-not (Test-Path .env)) { copy .env.example .env }      # preencha HONDA_PORTAL_URL e as contas das lojas
cd "C:\Projetos de Sistemas\brasmoto-backend"
if (-not (Test-Path .env)) { copy .env.example .env }      # preencha DB_NAME, DB_USER e DB_PASSWORD
```
Somente na primeira vez depois da separação dos composes: os containers antigos `brasmoto-bots` e
`brasmoto-frontend` foram criados pelo compose do backend e impedem os novos de subir (mesmo nome). Remova-os uma vez,
sem tocar em volumes:
```powershell
docker network create brasmoto-network
cd "C:\Projetos de Sistemas\brasmoto-backend"
docker compose up -d --build --remove-orphans
```

### 4.2 Subir o ambiente completo
```powershell
# 1. Rede compartilhada (uma vez por máquina; "already exists" pode ser ignorado)
docker network create brasmoto-network

# 2. Backend + PostgreSQL
cd "C:\Projetos de Sistemas\brasmoto-backend"
docker compose up -d --build

# 3. Bot com navegador visível
cd "C:\Projetos de Sistemas\brasmoto-bots"
docker compose -f compose.yml -f compose.dev.yml up -d --build

# 4. Frontend
cd "C:\Projetos de Sistemas\brasmoto-frontend"
docker compose up -d --build
```

Para subir só o bot, execute os passos 1 e 3.

| O quê | Endereço |
|---|---|
| Frontend | http://localhost:3000 |
| Backend | http://localhost:8080/brasmoto/api |
| Swagger do bot | http://127.0.0.1:8081/docs |
| Saúde do bot | http://127.0.0.1:8081/api/v1/health |
| Navegador do bot (noVNC) | http://127.0.0.1:6080/vnc.html (clique em "Connect") |

### 4.3 Testar o bot pelo Swagger
1. Abra o noVNC (http://127.0.0.1:6080/vnc.html) e clique em "Connect"; a tela fica preta até o navegador abrir.
2. No Swagger (http://127.0.0.1:8081/docs), em `POST /api/v1/momento-magico/execucoes`, clique em "Try it out" e envie:
```json
{
  "execucaoId": "<uuid da execução>",
  "veiculoId": "<uuid do veículo>",
  "chassi": "<chassi real>",
  "loja": "ILH"
}
```
3. A resposta é `202` sem corpo. O Chromium abre sozinho no noVNC e faz login, matrícula e vídeo. Na avaliação, a
   própria pessoa responde e finaliza pelo noVNC (prazo de 30 min).
4. Acompanhe com `docker logs -f brasmoto-bots` (`chassi.finalizado` e `resultado.obtido`). Prints de diagnóstico:
   `C:\Projetos de Sistemas\brasmoto-bots\screenshots`.

Use somente chassis reais que ainda não concluíram o treinamento, um por vez.

### 4.4 Acompanhar
```powershell
docker ps --format "table {{.Names}}\t{{.Status}}"
docker logs -f brasmoto-backend
docker logs -f brasmoto-bots
docker logs -f brasmoto-frontend
```

### 4.5 Depois de alterar o código ou o `config/`
```powershell
cd "C:\Projetos de Sistemas\brasmoto-bots"
docker compose -f compose.yml -f compose.dev.yml up -d --build
```

### 4.6 Parar
```powershell
cd "C:\Projetos de Sistemas\brasmoto-frontend"; docker compose down
cd "C:\Projetos de Sistemas\brasmoto-bots"; docker compose -f compose.yml -f compose.dev.yml down
cd "C:\Projetos de Sistemas\brasmoto-backend"; docker compose down
```
`docker compose down` preserva os dados do PostgreSQL (volume `postgres_data`). Nunca use `down -v`.

Sem Docker, veja [7.1 Execução local](#71-execução-local).

## 5. Arquitetura e estrutura do projeto
Clean Architecture + Portas e Adaptadores (hexagonal). As dependências apontam para dentro
(`interfaces`/`controller` → `aplicacao` → `dominio`; `infraestrutura` implementa os contratos de `aplicacao`).
Cada bot tem os próprios controllers, requests e responses; a pasta `api/` guarda só o que é global (aplicação
FastAPI e healthcheck). `shared/` é genérico para qualquer bot.

```
src/brasmoto_bots/
  api/                         entrada HTTP global
    aplicacao.py               criar_aplicacao: monta o FastAPI e registra os routers
    controller/                health_controller (GET /api/v1/health)
      request/                 modelos de entrada globais (vazio)
      response/                RespostaDeSaude
    main.py                    inicia o servidor Uvicorn
  bots/momento_magico/
    controller/                momento_magico_controller (POST /api/v1/momento-magico/execucoes)
      request/                 SolicitacaoExecucao, ChassiSolicitado
      response/                momento_magico_response: StatusVeiculo, StatusExecucao, ResultadoVeiculo,
                               ResultadoExecucao (corpo do callback)
    dominio/                   Python puro: sem Playwright, HTTP ou YAML
      enumeracoes/             StatusDaEtapa, EtapaMomentoMagico
      objetos_de_valor/        Credenciais (ocultas nos logs), ResultadoDaEtapa
      excecoes/                ErroDeDominio, CredenciaisInvalidas, ChassiInvalido
    aplicacao/
      contratos/entrada/       ProcessarMomentoMagico
      contratos/saida/         PortalDeTreinamento, CursoMomentoMagico (implementados pela infraestrutura)
      dto/requisicoes|respostas/  RequisicaoMomentoMagico, RespostaMomentoMagico, RespostaDoChassi
      casos_de_uso/            CasoDeUsoMomentoMagico (uma etapa com falha nunca lança exceção)
    infraestrutura/
      navegador/               SessaoDoNavegador (Playwright/Chromium)
      portal/                  PortalAcademia (PortalDeTreinamento), PaginasMomentoMagico (CursoMomentoMagico)
      integracao/              ClienteDeCallback (envio HTTP do resultado ao backend Java)
    interfaces/
      validacao_do_chassi.py   validar_chassi: valida e normaliza o chassi na entrada da API
      integracao/              ExecutorDeExecucoes, traducao
    configuracoes.py           configurações do bot (seção bots.momento_magico dos YAML de config/)
    main.py                    raiz de composição: liga os adaptadores ao caso de uso do Momento Mágico
  shared/                      genérico para qualquer bot
    configuration/             carregador dos YAML de config/ (loader) e configurações globais (application)
    exceptions/                BrasmotoError, ConfigError
    logging/                   configuração do console, linhas estruturadas `evento chave=valor`
    modelos/                   ModeloBase (Pydantic: camelCase no JSON, imutável)
    observability/             id da execução propagado para todas as linhas de log
config/                        application.yml, application-dev.yml, application-prod.yml
  bots/momento-magico.yml      configurações próprias do bot (um arquivo por bot)
docker/                        iniciar-visual.sh, verificar-saude.py (estágio visual)
Dockerfile, compose.yml, compose.dev.yml, .dockerignore   execução em container
requirements.in / requirements.txt   dependências diretas e fixadas
screenshots/                   capturas de tela geradas em falhas (não versionadas)
```

## 6. Configuração

### 6.1 Arquivos YAML
Ficam em `config/`, na raiz. O carregador os localiza pela raiz do projeto, em qualquer diretório de execução
(`CONFIG_DIR` aponta outra pasta).

| Arquivo | Conteúdo |
|---|---|
| `application.yml` | Somente o global: `aplicacao`, `api` (host `0.0.0.0`, porta `8081`, prefixo `/api/v1`) e `logging` |
| `application-dev.yml` | Desenvolvimento: API em `127.0.0.1`, log `DEBUG`, Chrome visível, ações em câmera lenta |
| `application-prod.yml` | Produção: Chromium com `headless: false` (tela virtual do estágio `visual`), velocidade máxima |
| `bots/momento-magico.yml` | Tudo do bot Honda: seletores do login, fluxo do `momento_magico` e `integracao` (callback) |

O arquivo de um bot só é lido quando o bot é executado (na API, a cada execução recebida); a API sobe só com as
configurações globais. Um novo bot ganha `config/bots/<nome>.yml` (chave `bots.<nome com _>`), carregado com
`load_configuration("<nome>")`.

### 6.2 Ambiente, precedência e sobrescrita
- `APP_ENV` (variável de ambiente do processo; padrão `dev`) escolhe o perfil `application-<APP_ENV>.yml`.
- Precedência: variáveis de ambiente > perfil > `bots/<bot>.yml` > `application.yml`, com mesclagem profunda.
- Qualquer chave pode ser sobrescrita por uma variável com o caminho completo dela em maiúsculas, por exemplo
  `API_PORTA`, `LOGGING_NIVEL`, `BOTS_MOMENTO_MAGICO_NAVEGADOR_HEADLESS` e
  `BOTS_MOMENTO_MAGICO_INTEGRACAO_URL_CALLBACK`. O valor é convertido para o tipo do YAML (texto, inteiro, decimal ou
  booleano: `true/false`, `1/0`, `yes/no`, `on/off`); valor inválido gera `[ERRO DE CONFIGURAÇÃO]`.
- Validações ao carregar: tempos maiores que zero, atrasos e pausas não negativos, velocidades de vídeo maiores que
  zero, `navegador.canal` igual a `chrome` ou `chromium` (vazio usa o Chromium do Playwright), quantidade de perguntas
  da avaliação igual à de textos configurados e parâmetros de callback maiores que zero.

### 6.3 Integração com o backend (`integracao`)
| Chave | Padrão | Descrição |
|---|---|---|
| `integracao.url_callback` | `""` | URL para onde o bot envia o resultado de cada execução. Vazia: o `POST /execucoes` responde `503` |
| `integracao.tentativas_callback` | `5` | Tentativas de envio do callback |
| `integracao.intervalo_callback_s` | `15` | Intervalo base entre tentativas (cresce a cada tentativa: 15s, 30s, 45s...) |
| `integracao.tempo_limite_callback_s` | `10` | Tempo limite de cada envio |

O `config/bots/momento-magico.yml` aponta para o backend Java pela rede `brasmoto-network`:
`http://backend:8080/brasmoto/api/bots/momento-magico/execucoes/resultado`. O backend registra o resultado na execução
em andamento do Momento Mágico. Fora do Docker (bot rodando no Windows), sobrescreva com
`BOTS_MOMENTO_MAGICO_INTEGRACAO_URL_CALLBACK=http://localhost:8080/brasmoto/api/bots/momento-magico/execucoes/resultado`.

### 6.4 Variáveis de ambiente e credenciais
| Variável | Obrigatória | Descrição |
|---|---|---|
| `HONDA_PORTAL_URL` | para o bot Honda | URL do portal, sem usuário/senha; `https://` em `prod` |
| `HONDA_CONTA_<LOJA>_USUARIO` | por loja | Número da loja, usado como login (`<LOJA>`: ILH, PSG, ITM, EUN, ITB, TXF, ITP) |
| `HONDA_CONTA_<LOJA>_SENHA` | por loja | Senha da conta da loja |
| `APP_ENV` | não | `dev` (padrão) ou `prod` |
| `ENV_FILE` | não | Outro arquivo de variáveis (somente em `dev`) |
| `CONFIG_DIR` | não | Outra pasta de configuração |

- **Desenvolvimento:** copie `.env.example` para `.env` e preencha. O `.env` só é lido quando o ambiente é `dev` e é
  ignorado pelo Git. Um `APP_ENV` escrito dentro do `.env` nunca é usado.
- **Produção:** o Python não lê o `.env`; as variáveis chegam ao processo pelo `env_file` do Compose, a partir do
  `.env` da EC2 (fora do Git e da imagem). Veja [7.4](#74-docker-produção-ec2).
- A API sobe sem as credenciais Honda; elas só são exigidas quando uma execução é processada. Credenciais nunca ficam
  em YAML, Dockerfile, Compose ou README.

## 7. Execução

### 7.1 Execução local
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
if (-not (Test-Path .env)) { copy .env.example .env }
$env:PYTHONPATH = "src"
```
```powershell
python -m brasmoto_bots.api.main          # API em 127.0.0.1:8081 (dev)
```
O bot é operado somente pela API (Swagger em `/docs` ou Postman). Os chassis devem ser os que o vendedor realmente
entregou; o bot não procura nem testa números.

### 7.2 Docker: arquivos
| Arquivo | Responsabilidade |
|---|---|
| `Dockerfile` | Imagem `python:3.15.3-slim-bookworm` com três estágios. `base`: `libatomic1`, dependências de `requirements.txt`, Chromium do Playwright com as bibliotecas de sistema, `src/`, `config/` e a pasta `screenshots` do usuário `bots`. `visual`: acrescenta Xvfb, fluxbox, x11vnc, noVNC e websockify e inicia `docker/iniciar-visual.sh` (navegador visível numa tela virtual; usado em desenvolvimento e em produção, porque o portal nega o Chromium headless). `api` (padrão do `docker build` sem `--target`): somente a API, sem componente gráfico; não é usado pelos composes. Roda como usuário `bots` (sem root). |
| `docker/iniciar-visual.sh` | Sobe o Xvfb em `:99`, o fluxbox, o x11vnc (somente `127.0.0.1` dentro do container, sem senha) e o noVNC na porta 6080; depois inicia a API. |
| `docker/verificar-saude.py` | Healthcheck do estágio `visual`: API respondendo, display ativo, VNC e noVNC abertos. |
| `compose.yml` | **Produção** (EC2) e base do desenvolvimento: imagem `${BOT_IMAGE}` do ECR (padrão `brasmoto-bots:visual`), `build` do estágio `visual` (usado só com `--build` ou se a imagem não existir, por isso a EC2 faz `docker compose pull` antes do `up`), `APP_ENV=prod` (Chromium com `headless: false` na tela virtual), `env_file: .env`, **nenhuma porta publicada** (nem a API nem o noVNC), rede externa `brasmoto-network` com alias `bot`, volume `screenshots`, `restart: unless-stopped`, healthcheck `verificar-saude` (API, display, VNC e noVNC) e logs rotacionados (10 MB × 3). |
| `compose.dev.yml` | Sobreposição de **desenvolvimento**: `APP_ENV=dev`, `API_HOST=0.0.0.0`, Chromium com `headless=false`, portas `127.0.0.1:8081` (API e Swagger) e `127.0.0.1:6080` (noVNC), prints em `./screenshots` e `restart: "no"`. |
| `.dockerignore` | Mantém fora do build `.git`, `.venv`, `.env` e `.env.*` (exceto `.env.example`), caches, logs e capturas de tela. `src/` e `config/` não são excluídos. |

O `.env` nunca entra na imagem. O `config/` entra: uma alteração nos YAML só vale no container depois de reconstruir
a imagem.

A rede `brasmoto-network` é externa: é criada uma vez por máquina (`docker network create brasmoto-network`) e
compartilhada pelos composes do backend, do bot e do frontend. Nela, o bot é `bot:8081` e o backend é `backend:8080`.

### 7.3 Docker: desenvolvimento (navegador visível)
```powershell
docker network create brasmoto-network      # uma vez; erro "already exists" pode ser ignorado
docker compose -f compose.yml -f compose.dev.yml up -d --build
```
- Swagger: `http://127.0.0.1:8081/docs`.
- Navegador: `http://127.0.0.1:6080/vnc.html` (clique em "Connect"). O Chromium abre sozinho quando uma execução
  começa.
- Prints de diagnóstico: `screenshots/` deste repositório.
```powershell
docker compose -f compose.yml -f compose.dev.yml ps
docker compose -f compose.yml -f compose.dev.yml logs -f brasmoto-bots
docker compose -f compose.yml -f compose.dev.yml down
```

### 7.4 Docker: produção (EC2)
A imagem é construída na pipeline com `--target visual` e publicada no Amazon ECR; a EC2 não faz build. Na pasta do
`compose.yml` na EC2, um `.env` (permissão `600`, fora do Git) contém:

| Variável | Conteúdo |
|---|---|
| `BOT_IMAGE` | Imagem do ECR, por exemplo `<conta>.dkr.ecr.<regiao>.amazonaws.com/brasmoto-bots:<tag>` |
| `HONDA_PORTAL_URL`, `HONDA_CONTA_<LOJA>_USUARIO`, `HONDA_CONTA_<LOJA>_SENHA` | Portal e contas das lojas |
| `BOTS_MOMENTO_MAGICO_INTEGRACAO_URL_CALLBACK` | Opcional: o padrão do YAML já é `http://backend:8080/brasmoto/api/bots/momento-magico/execucoes/resultado` |

```bash
docker network create brasmoto-network      # uma vez
docker compose pull
docker compose up -d
docker compose ps
docker compose logs -f brasmoto-bots
```
Em produção o Chromium roda com `headless: false` numa tela virtual (Xvfb) dentro do container, porque o portal nega
o Chromium headless ("Access Denied"). Nenhuma porta é publicada no host: a API só é alcançada pelo backend na
`brasmoto-network`, e o noVNC (6080) fica fechado; para ver a tela, é preciso publicar `127.0.0.1:6080:6080` na EC2 e
acessar por túnel (SSM ou SSH), nunca pela internet. Os prints ficam no volume `screenshots`. Não atualize o container durante um lote: a execução em
andamento fica só em memória e se perde. `docker compose config` imprime os valores das variáveis: não compartilhe sua
saída.

### 7.5 Imagem e comandos úteis
| Objetivo | Comando |
|---|---|
| Construir a imagem de desenvolvimento (`brasmoto-bots:visual`) | `docker compose -f compose.yml -f compose.dev.yml build` |
| Construir a imagem de produção (`brasmoto-bots:visual`) | `docker build --target visual -t brasmoto-bots:visual .` |
| Listar imagens | `docker images` |
| Estado e saúde do container | `docker compose ps` |
| Logs em tempo real | `docker compose logs -f brasmoto-bots` |
| Parar e remover o container | `docker compose down` |

Em desenvolvimento, acrescente `-f compose.yml -f compose.dev.yml` logo após `docker compose`. A imagem contém Python,
FastAPI, Uvicorn, Playwright e o Chromium (com o Chrome Headless Shell em `/ms-playwright`) e tem cerca de 2 GB.

## 8. API HTTP
Base: `http://127.0.0.1:8081` em desenvolvimento; na rede `brasmoto-network`, `http://bot:8081` (em produção, a
única forma de acesso). O prefixo `/api/v1` (`api.prefixo`) vale para os endpoints da aplicação; a documentação
automática fica na raiz. O JSON usa camelCase.

| Recurso | Método e URL |
|---|---|
| Healthcheck | `GET /api/v1/health` → `{"status":"UP","nome":"brasmoto-bots","ambiente":"dev"}` |
| Execução do Momento Mágico | `POST /api/v1/momento-magico/execucoes` |
| Swagger | `/docs` |
| ReDoc | `/redoc` |
| OpenAPI | `/openapi.json` |

Não há autenticação: a proteção é a rede interna do Docker.

### 8.1 `POST /api/v1/momento-magico/execucoes`
Corpo:
```json
{
  "execucaoId": "7b1e2c34-9a0d-4f6e-8c51-2d9b6a4e1f20",
  "veiculoId": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "chassi": "9C2XXXXXXXXXXXXXX",
  "loja": "ILH"
}
```

| Resposta | Situação |
|---|---|
| `202` sem corpo | execução aceita; o processamento continua em segundo plano |
| `409` | já existe uma execução em andamento (o bot processa uma por vez) |
| `422` | corpo inválido (`chassi` ou `loja` vazios, `execucaoId` ou `veiculoId` que não são UUID) |
| `503` | configuração inválida (por exemplo, `integracao.url_callback` vazia) |

É um chassi por requisição. O formato do chassi não é validado no corpo: chassi inválido volta como `ERRO` no
callback. Loja sem conta cadastrada também volta como `ERRO`, sem abrir o navegador.

Atenção: no Swagger, "Try it out" neste endpoint inicia uma execução real no portal Honda.

### 8.2 Callback do resultado
Ao terminar, o bot envia `POST` para `integracao.url_callback` com:
```json
{
  "status": "CONCLUIDO",
  "quantidadeProcessada": 2,
  "quantidadeConcluida": 1,
  "quantidadeErro": 0,
  "mensagem": "Execução finalizada em 912s.",
  "veiculos": [
    { "veiculoId": "...", "chassi": "...", "status": "CONCLUIDO", "mensagem": "[verificacao_da_conclusao] ..." },
    { "veiculoId": "...", "chassi": "...", "status": "FALHA_TEMPORARIA", "mensagem": "Não processado nesta execução; ..." }
  ]
}
```

| `status` da execução | Significado |
|---|---|
| `CONCLUIDO` | o login foi feito e o lote foi percorrido, independentemente do resultado de cada veículo |
| `ERRO` | a execução não pôde ser feita (falha no login, no navegador ou falha geral) |

| `status` do veículo | Quando |
|---|---|
| `CONCLUIDO` | o portal confirmou a conclusão, ou o chassi já estava cadastrado ou concluído no curso (registrado no log `resultado.ja_cadastrado_considerado_concluido`) |
| `FALHA_TEMPORARIA` | pode ser tentado de novo: bloqueio (MFA, Access Denied, sessão perdida, matrícula em andamento de outro chassi), erro técnico, prazo do vendedor esgotado, login com falha ou chassi não processado porque o lote parou |
| `ERRO` | chassi com formato inválido, ou falha de uma etapa (por exemplo, matrícula recusada pelo portal ou vídeo recusado) |

`quantidadeConcluida` conta os `CONCLUIDO`; `quantidadeErro`, os `ERRO`. A `mensagem` de cada veículo começa pela
etapa em que ele parou (`[matricula]`, `[video]`, `[abertura_da_avaliacao]`, `[resposta_do_vendedor]`,
`[verificacao_da_conclusao]`). Recusas `4xx` do backend (exceto `408` e `429`) não são repetidas.

## 9. Bot Honda (momento_magico)

### 9.1 Escopo
- Momento Mágico (pela API): faz o login uma vez e, para cada chassi, matricula no Momento Mágico (ou retoma o curso
  em andamento), assiste ao vídeo inteiro, abre a avaliação, acompanha o vendedor respondendo e só considera concluído
  quando o portal confirma a conclusão.

### 9.2 Etapas e status internos
Por chassi: `matricula` → `video` → `abertura_da_avaliacao` → `resposta_do_vendedor` → `verificacao_da_conclusao`. O
chassi para na primeira etapa sem sucesso. Se as etapas terminarem antes da verificação da conclusão, o resultado é
`ERRO`.

| Status (`StatusDaEtapa`) | Significado | Lote | Status enviado ao backend |
|---|---|---|---|
| `SUCESSO` | o portal mostrou um indicador de conclusão (`momento_magico.avaliacao.indicadores_de_conclusao`) depois da finalização pelo vendedor | próximo chassi | `CONCLUIDO` |
| `JA_CONCLUIDO` | chassi duplicado ("Erro ao salvar ficha: Número de chassis já cadastrado no curso" com "Curso: Momento Mágico", "Turma: Momento Mágico" e o próprio chassi no campo CHASSI); já cadastrado com indicador de conclusão; curso retomado ou avaliação que já mostram a conclusão. Nada é repetido | próximo chassi | `CONCLUIDO` |
| `AGUARDANDO_VENDEDOR` | o prazo do acompanhamento (`momento_magico.avaliacao.prazo_resposta_vendedor_ms`, 30 min) terminou sem a avaliação finalizada | **o lote para** | `FALHA_TEMPORARIA` |
| `FALHA` | já cadastrado sem conclusão confirmada, outro erro de matrícula, vídeo recusado, sequência obrigatória bloqueada, recusa durante o acompanhamento, conclusão não exibida a tempo (print em `screenshots/`) | próximo chassi | `ERRO` |
| `BLOQUEADO` | verificação adicional (código de verificação, autenticação em dois fatores/MFA), Access Denied, sessão perdida, matrícula em andamento sem o chassi na tela, falha ao voltar à página inicial, estado da avaliação não identificado ou contraditório | **o lote para** | `FALHA_TEMPORARIA` |
| `ERRO` | falha técnica (tempo esgotado, elemento não encontrado, exceção) | próximo chassi | `FALHA_TEMPORARIA` |

O login usa os mesmos status (`SUCESSO`, `FALHA`, `BLOQUEADO`, `ERRO`). Um login sem sucesso para o lote antes de
qualquer chassi. O portal só permite um Momento Mágico em andamento por vez: um chassi que fica no meio do curso
impede a matrícula dos seguintes.

### 9.3 Matrícula ou retomada
A página inicial do portal é a referência; o bot não guarda progresso.
- Momento Mágico em "Cursos em andamento": clica em "Continuar estudando" e não matricula de novo. A matrícula
  existente só é usada se o número do chassi atual aparecer no card do curso ou na página do curso aberta; sem isso o
  chassi é `BLOQUEADO` e nada é feito no curso (o histórico não mostra o chassi). Se o curso retomado já mostrar a
  conclusão, o chassi é `JA_CONCLUIDO`.
- "Você não está matriculado em nenhum curso": clica no "Clique aqui" dessa mensagem e matricula (catálogo,
  "Saiba mais", "Matricule-se", "Não possuo QR Code"). Antes de "Salvar", o bot confere o chassi no campo e
  "Curso: Momento Mágico" e "Turma: Momento Mágico"; se algo não conferir, `FALHA` sem salvar.
- Nenhum dos dois: `FALHA` (ou `BLOQUEADO` diante de verificação adicional/MFA ou Access Denied).
- Depois de uma interrupção, basta enviar o mesmo chassi de novo.

### 9.4 Vídeo
- O estado do player (`ended`) nunca prova a conclusão. O vídeo volta a 00:00 pelo próprio player e é reproduzido
  inteiro em 1.5x (`momento_magico.video.velocidade`; se o player trocar a velocidade, ela é reposta); os trechos
  reproduzidos são conferidos.
- Depois do fim, o bot espera `momento_magico.video.espera_registro_ms` e sai do player pelo X (ou por "Próximo").
- Se o portal abrir a janela "Atenção" ("Você não assistiu o video até o final... Deseja realmente sair desta
  tela?"), o bot clica em "Não" (nunca em "Sim"), volta o vídeo a 00:00 e reproduz inteiro de novo em 2x
  (`momento_magico.video.velocidade_segunda_tentativa`). Se a janela aparecer de novo, o chassi é `FALHA` com print;
  não há terceira tentativa.
- O reinício e a velocidade usam o próprio elemento de vídeo (`currentTime = 0`, `playbackRate`).
- No primeiro lote real, o portal recusou o vídeo nas duas velocidades; a causa ainda não foi identificada.

### 9.5 Avaliação
- O bot abre a avaliação ("Visualização de Conteúdo") e lê o estado: aviso de tentativa única, pergunta na tela,
  aprovação ou bloqueio. Não clica no aviso, nas alternativas, em "Finalizar Avaliação" nem na confirmação.
- O bot não avisa ninguém quando a avaliação abre. Quem estiver no navegador visível (noVNC) clica em "Sim" no aviso,
  responde às duas perguntas e finaliza. Enquanto isso, o bot só acompanha a tela
  e registra no log: tentativa iniciada, pergunta exibida e alternativas visíveis, alternativa marcada pelo vendedor,
  janela "Avaliação - Finalizar" aberta, ambígua ou fechada, e perguntas simultâneas.
- Recusa do portal durante o acompanhamento (sequência bloqueada ou vídeo não concluído) termina o chassi em `FALHA`;
  sessão perdida, em `BLOQUEADO`; prazo esgotado, em `AGUARDANDO_VENDEDOR`.
- Diálogos do navegador (`confirm`/`alert`) são recusados pelo bot, exceto enquanto o vendedor está no controle.
- O acompanhamento ainda não foi executado no portal real.

### 9.6 Verificação da conclusão
Finalizar a avaliação não é conclusão. O indicador é a mensagem do portal "Você já navegou por todo o conteúdo e
atingiu o aproveitamento necessário para aprovação". Depois da finalização, as telas são conduzidas em ordem:
1. tela de resultado ("Finalizada em:" e "Nota:"), esperada por até
   `momento_magico.avaliacao.tela_de_resultado.tempo_espera_ms`; data e nota vão para o log e sozinhas não provam a
   conclusão;
2. o X dessa tela, e o bot espera a tela sumir;
3. a mensagem de aprovação (janela "Aviso"), esperada por até `tempo_limite_conclusao_ms`;
4. o "OK" dessa janela, só com a mensagem visível;
5. a janela "Deseja Avaliar ou Comentar sobre o curso?", fechada por "Fechar" se aparecer, sem estrelas nem
   comentário (ela nunca conta como conclusão). Se não fechar, o log `avaliacao.janela_do_curso_nao_fechada` recebe
   print e detalhes, e o fluxo segue.

Se uma tela esperada não aparecer, o chassi é `FALHA` com o estado atual, a URL e um print. Se o portal mostrar a
aprovação sem a tela de resultado, os passos 1 e 2 são pulados.

### 9.7 Lote e logs
- Os chassis são processados um por vez, na ordem recebida, na mesma sessão do navegador. Entre um chassi e outro, o
  bot volta à página inicial por uma navegação completa (passando por `about:blank`).
- Cada execução recebe um id mostrado em todas as linhas de log, por exemplo
  `INFO [35cd45fa9ef5] etapa.finalizada etapa=login status=SUCESSO duracao_ms=8123 mensagem='...'`. O log do lote termina com
  `lote.finalizado ... concluidos=N ja_concluidos=N falhas=N nao_processados=N`.

## 10. Docker: estado da validação e limitações

### Navegador visível (desenvolvimento)
Pelo `compose.dev.yml`, o bot usa o estágio `visual` com `APP_ENV=dev`, `BOTS_MOMENTO_MAGICO_NAVEGADOR_CANAL=chromium`
(a imagem não tem Google Chrome) e `BOTS_MOMENTO_MAGICO_NAVEGADOR_HEADLESS=false`. As credenciais vêm do `.env` local e
não entram na imagem. A API e o noVNC são publicados somente em `127.0.0.1` (`8081` e `6080`), sem senha: o acesso é
limitado à própria máquina, e a porta VNC (5900) não sai do container. As duas perguntas da avaliação são respondidas
apenas pela pessoa, pelo noVNC.

| Item | Situação |
|---|---|
| Build da imagem e `docker compose up` do ambiente integrado (compose único do backend, configuração anterior) | validado |
| Composes separados na `brasmoto-network`, contrato novo e callback (lote de 10 pelo agendador) | validados até o login |
| Login com Chromium headless no container | **bloqueado pelo portal** ("Access Denied") |
| Produção pelo estágio `visual` com `headless: false` | **não executada** |
| Chromium visível no noVNC | validado |
| Login no portal dentro do container | validado |
| Matrícula no portal dentro do container | validada |
| Vídeo | **recusado pelo portal** no primeiro lote real |
| Acompanhamento da avaliação e conclusão no portal real | **não executados** |
| Contrato atual com o backend Java (request só com `chassis`, `202` sem corpo, callback sem id na URL) | ajustado no backend; **não executado** |

Limitações conhecidas:
- A execução em andamento fica só em memória: se o container reiniciar, ela se perde. Não há deduplicação de
  solicitações repetidas depois que uma execução termina.
- O portal nega o Chromium headless ("Access Denied"), por isso todos os ambientes usam `headless: false`. Em
  produção, com o noVNC fechado, ninguém responde à avaliação: os chassis que chegarem a ela terminam em
  `AGUARDANDO_VENDEDOR`.
- O perfil `dev` usa `canal: chrome` (Google Chrome), que a imagem não instala; o `compose.dev.yml` troca para
  `chromium`.
- O `requirements.txt` foi compilado no Windows e não inclui o `uvloop`; no Linux o Uvicorn usa o loop padrão do Python.
- O bot não detecta CAPTCHA nem espera alguém resolvê-lo: se o portal exigir um, o login termina em `FALHA`
  (formulário de login ainda visível) e os chassis voltam como `FALHA_TEMPORARIA`. Não há tentativa de contornar
  CAPTCHA ou MFA.
- Não há aviso quando a avaliação abre: se ninguém finalizar no noVNC dentro de 30 min, o chassi termina em
  `AGUARDANDO_VENDEDOR` e o lote para.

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

Update dependencies (deliberately):
```
pip-compile --strip-extras --upgrade-package playwright requirements.in   # a single package
pip-compile --strip-extras --upgrade requirements.in                      # everything
pip-compile --strip-extras requirements-dev.in
pip-sync requirements.txt requirements-dev.txt
playwright install chromium   # a new Playwright version needs its matching browser build
```
Always compile `requirements.in` before `requirements-dev.in`, since the latter is constrained by it.

## 12. Testes
O projeto não tem testes automatizados: o diretório `tests/` foi removido.

## 13. Segurança
- Credenciais só por variável de ambiente (`.env` em desenvolvimento, ignorado pelo Git; segredos do ambiente em
  produção). Nunca em YAML, Dockerfile, Compose, imagem ou README.
- Usuário e senha ficam fora do `repr` dos objetos e dos logs.
- A imagem roda como usuário sem privilégios e o Compose usa `no-new-privileges`.
- Em produção, `HONDA_PORTAL_URL` exige `https://`.
- A API não tem autenticação. Em produção nenhuma porta é publicada (acesso só pela `brasmoto-network`); em
  desenvolvimento, a API e o noVNC ficam só em `127.0.0.1`.
- O bot não responde à avaliação nem contorna CAPTCHA ou MFA.

## 14. Fora do escopo atual
Fila persistente e mais de uma execução simultânea, autenticação da API, novos bots e integração com o AWS Secrets
Manager (a estrutura de configuração por variáveis de ambiente foi mantida para isso).

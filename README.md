# Brasmoto: como rodar o sistema

Os três projetos ficam lado a lado em `C:\Projetos de Sistemas`. É preciso ter o Docker Desktop aberto.

## 1. Preparação (só na primeira vez)

```powershell
docker network create brasmoto-network
```

Em `brasmoto-backend`, crie o `.env`:

```
DB_NAME=
DB_USER=
DB_PASSWORD=
```

Em `brasmoto-bots`, crie o `.env` a partir do `.env.example`:

```
HONDA_PORTAL_URL=https://www.honda.com.br/academiadevendas
HONDA_CONTA_EUN_USUARIO=
HONDA_CONTA_EUN_SENHA=
HONDA_LOJA_UNICA=EUN
```

`HONDA_LOJA_UNICA` faz todas as lojas usarem a conta indicada. Quando cada loja tiver conta, apague essa linha e
preencha `HONDA_CONTA_<LOJA>_USUARIO` e `HONDA_CONTA_<LOJA>_SENHA`.

## 2. Subir

Nesta ordem. O envio automático de chassis **começa ligado** e faz matrículas reais no portal; para subir sem ele,
veja a seção 4.

```powershell
cd "C:\Projetos de Sistemas\brasmoto-bots"
docker compose up -d --build

cd "C:\Projetos de Sistemas\brasmoto-backend"
docker compose up -d --build

cd "C:\Projetos de Sistemas\brasmoto-frontend"
docker compose up -d --build
```

| O quê | Endereço |
|---|---|
| Sistema (front) | http://localhost:3000 |
| Backend | http://localhost:8080/brasmoto/api |
| Bot (Swagger) | http://127.0.0.1:8081/docs |
| Tela do navegador do bot | http://127.0.0.1:6080/vnc.html |
| Banco de dados | localhost:5432 |

## 3. Logs

`Ctrl+C` sai dos logs sem parar o sistema.

```powershell
docker ps
docker logs -f --tail 100 brasmoto-bots
docker logs -f --tail 100 brasmoto-backend
```

## 4. Envio de chassis

Com o envio automático, sai um chassi por vez, em dias úteis, das 08:00 às 18:00.

```powershell
cd "C:\Projetos de Sistemas\brasmoto-backend"

# desligar ("true" para ligar)
$env:BOT_MOMENTO_MAGICO_AGENDADOR_HABILITADO="false"
docker compose up -d backend

# enviar um chassi manualmente
Invoke-RestMethod -Method Post http://localhost:8080/brasmoto/api/bots/momento-magico/execucoes
```

## 5. Parar

```powershell
docker stop brasmoto-frontend brasmoto-backend brasmoto-bots brasmoto-postgres-dev
```

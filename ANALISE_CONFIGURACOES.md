Corrigi o build: a imagem foi construída com sucesso. O único arquivo que alterei foi o `Dockerfile`. Não rodei testes, não iniciei o navegador e não acessei o portal Honda.

## Correção
A imagem-base é Debian 12 (bookworm slim). O driver Node do Playwright precisa da `libatomic.so.1` para rodar o próprio `playwright install`, e essa biblioteca não vem na imagem slim. Instalei o pacote `libatomic1` pelo `apt` antes desse comando, na mesma camada:

```dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && pip install -r requirements.txt \
    && playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/*
```
Fiz o `apt-get update` uma vez só, e o `--no-install-recommends` evita pacotes extras. A instalação das demais dependências do Chromium e a limpeza do apt continuam como estavam.

## Resultado real
- `docker build` terminou sem erro. A etapa do Playwright baixou o Chromium e o Chrome Headless Shell versão 160.
- **Verificações na imagem, sem iniciar o navegador:**
  - O processo roda como `bots` (uid 10001), sem root.
  - O Python é 3.15.3, com `playwright` 1.66.0, `fastapi` 0.168.3 e `uvicorn` 0.58.0, as mesmas versões do `requirements.txt`.
  - `/ms-playwright` contém `chromium-1259`, `chromium_headless_shell-1259` e `ffmpeg-1013`.
  - O `ldd` dos dois executáveis do Chromium não acusou nenhuma biblioteca faltando.
  - Não há `.env` dentro da imagem.
- **API no container:** subi um container com `APP_ENV=prod`, e `GET /api/v1/health` respondeu 200 com `{"status":"UP","nome":"brasmoto-bots","ambiente":"prod"}`. O comando do healthcheck, executado dentro do container, também retornou 200. Depois removi o container.

## Observações
- A imagem tem 1,99 GB. O peso vem do Chromium e do Headless Shell que o `playwright install chromium` instala juntos. Se produção só usar o canal `chromium`, dá para reduzir, mas ainda não analisei isso.
- Deixei a imagem `brasmoto-bots:validacao` no seu Docker. Para apagá-la: `docker rmi brasmoto-bots:validacao`.
- Ainda não rodei o `docker compose up` completo, só `docker build` e `docker run`. A automação Honda dentro do container continua sem validação.

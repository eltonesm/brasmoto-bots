FROM python:3.15.3-slim-bookworm AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app/src \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

WORKDIR /app

COPY requirements.txt ./
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && pip install -r requirements.txt \
    && playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --system --uid 10001 --create-home --shell /usr/sbin/nologin bots

COPY src ./src
COPY config ./config

RUN mkdir -p /app/screenshots && chown bots:bots /app/screenshots

EXPOSE 8081


FROM base AS visual

ENV DISPLAY=:99 \
    RESOLUCAO_TELA=1440x900x24 \
    PORTA_NOVNC=6080

RUN apt-get update \
    && apt-get install -y --no-install-recommends xvfb x11vnc fluxbox novnc websockify \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /tmp/.X11-unix \
    && chmod 1777 /tmp/.X11-unix

COPY docker/iniciar-visual.sh /usr/local/bin/iniciar-visual
COPY docker/verificar-saude.py /usr/local/bin/verificar-saude
RUN sed -i 's/\r$//' /usr/local/bin/iniciar-visual \
    && chmod 0755 /usr/local/bin/iniciar-visual /usr/local/bin/verificar-saude

USER bots

EXPOSE 6080

CMD ["iniciar-visual"]


FROM base AS api

USER bots

CMD ["python", "-m", "brasmoto_bots.api.main"]

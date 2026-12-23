#!/bin/sh
set -eu

numero_display="${DISPLAY#:}"
socket_display="/tmp/.X11-unix/X${numero_display}"

Xvfb "${DISPLAY}" -screen 0 "${RESOLUCAO_TELA}" -nolisten tcp -ac >/dev/null 2>&1 &

tentativas=0
while [ ! -S "${socket_display}" ]; do
    tentativas=$((tentativas + 1))
    if [ "${tentativas}" -gt 50 ]; then
        echo "Xvfb não iniciou em ${DISPLAY}." >&2
        exit 1
    fi
    sleep 0.2
done

fluxbox >/dev/null 2>&1 &

x11vnc -display "${DISPLAY}" -localhost -rfbport 5900 -nopw \
    -forever -shared -noxdamage -quiet >/dev/null 2>&1 &

websockify --web /usr/share/novnc "${PORTA_NOVNC}" 127.0.0.1:5900 >/dev/null 2>&1 &

echo "Navegador visível disponível pelo noVNC na porta ${PORTA_NOVNC} do container (display ${DISPLAY})."

exec python -m brasmoto_bots.api.main

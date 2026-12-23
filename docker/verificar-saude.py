#!/usr/local/bin/python
import os
import socket
import sys
import urllib.request


def api_responde() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8081/api/v1/health", timeout=3) as resposta:
            return resposta.status == 200
    except OSError:
        return False


def porta_aberta(porta: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", porta), timeout=3):
            return True
    except OSError:
        return False


def display_ativo() -> bool:
    numero = os.getenv("DISPLAY", ":99").lstrip(":").split(".")[0]
    return os.path.exists(f"/tmp/.X11-unix/X{numero}")


if __name__ == "__main__":
    verificacoes = (api_responde(), display_ativo(), porta_aberta(5900),
                    porta_aberta(int(os.getenv("PORTA_NOVNC", "6080"))))
    sys.exit(0 if all(verificacoes) else 1)

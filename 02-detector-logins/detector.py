import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta

PATRON = re.compile(
    r"^(\S+) .*?(Failed|Accepted) \S+ for (?:invalid user )?(\S+) from (\S+)"
)
MAX_FALLOS = 5
VENTANA = timedelta(minutes=5)


def leer_eventos(ruta):
    with open(ruta, encoding="utf-8", errors="replace") as archivo:
        for linea in archivo:
            m = PATRON.search(linea)
            if m:
                fecha, resultado, usuario, ip = m.groups()
                yield datetime.fromisoformat(fecha), resultado, usuario, ip


def fuerza_bruta(eventos):
    fallos = defaultdict(list)
    avisadas = set()
    for fecha, resultado, usuario, ip in eventos:
        if resultado != "Failed":
            continue
        fallos[ip] = [f for f in fallos[ip] if fecha - f <= VENTANA] + [fecha]
        if len(fallos[ip]) >= MAX_FALLOS and ip not in avisadas:
            avisadas.add(ip)
            print(f"[ALTA] {ip}: {len(fallos[ip])} fallos en 5 minutos")


def regla_critica(eventos):
    """[CRITICA] Acceso correcto después de 5 o más fallos desde la misma IP."""
    ventana = timedelta(minutes=1)
    fallos = defaultdict(list)
    for fecha, resultado, usuario, ip in eventos:
        if resultado == "Failed":
            fallos[ip].append(fecha)
        else:
            recientes = [f for f in fallos[ip] if fecha - f <= ventana]
            if len(recientes) >= 5:
                print(f"[CRITICA] {fecha:%d/%m %H:%M:%S} {ip} entró como {usuario} después de {len(recientes)} fallos en 1 minuto")


def regla_media(eventos):
    """[MEDIA] Una IP que prueba 4 o más usuarios distintos."""
    ventana = timedelta(minutes=5)
    intentos = defaultdict(list)
    avisadas = set()
    for fecha, resultado, usuario, ip in eventos:
        if resultado == "Failed":
            intentos[ip].append((fecha, usuario))
            usuarios = {u for f, u in intentos[ip] if fecha - f <= ventana}
            if len(usuarios) >= 4 and ip not in avisadas:
                avisadas.add(ip)
                nombres = ", ".join(sorted(usuarios))
                print(f"[MEDIA] {fecha:%d/%m %H:%M:%S} {ip} probó {len(usuarios)} usuarios distintos: {nombres}")


def regla_baja(eventos):
    """[BAJA] Accesos correctos entre las 0 y las 6."""
    for fecha, resultado, usuario, ip in eventos:
        if resultado == "Accepted" and fecha.hour in range(0, 6):
            print(f"[BAJA] {fecha:%d/%m %H:%M:%S} {ip} entró como {usuario}")


if __name__ == "__main__":
    # list() guarda los eventos: así las cuatro reglas pueden recorrerlos
    eventos = list(leer_eventos(sys.argv[1]))
    print(f"Eventos leídos: {len(eventos)}")
    fuerza_bruta(eventos)
    regla_critica(eventos)
    regla_media(eventos)
    regla_baja(eventos)

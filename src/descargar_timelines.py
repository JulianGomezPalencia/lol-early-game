"""Descarga lineas de tiempo (timeline-v5) adicionales de la API de Riot.

Uso:
    RIOT_API_KEY=... LOL_DATA_DIR=<carpeta de datos crudos> \\
        python src/descargar_timelines.py [--n 20000] [--semilla 42]

- Candidatas: las partidas validas de data/private/mapa_ids.csv (salida de extraer.py)
  que no tienen linea de tiempo en LOL_DATA_DIR/timelines.
- Elige --n al azar con semilla fija y las descarga a
  data/private/raw_extra/timelines/<match_id>.json.gz (todo queda en data/private/,
  que git ignora; los terminos de Riot no permiten redistribuir estos datos).
- Respeta el limite de una clave de desarrollo (100 solicitudes cada 2 minutos):
  una solicitud cada 1,25 s, y obedece Retry-After si llega un 429.
- Es reanudable: lo ya descargado se salta. 404 se registra y se sigue; 401/403
  (clave vencida o invalida) detiene el script.
- El registro va a data/private/descarga_timelines.log.
La clave se lee de la variable RIOT_API_KEY y nunca se escribe en disco.
"""
import argparse
import csv
import gzip
import json
import os
import random
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PRIV = RAIZ / "data" / "private"
DESTINO = PRIV / "raw_extra" / "timelines"
LOG = PRIV / "descarga_timelines.log"
URL = "https://americas.api.riotgames.com/lol/match/v5/matches/{}/timeline"
PAUSA_S = 1.25

try:  # el Python de python.org en macOS no trae certificados; certifi viene con jupyter
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    CTX = ssl.create_default_context()


def registrar(msg):
    linea = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(linea, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(linea + "\n")


def candidatas(dir_original):
    with open(PRIV / "mapa_ids.csv", newline="", encoding="utf-8") as f:
        ids = [fila["match_id"] for fila in csv.DictReader(f)]
    # Solo se excluyen las de la primera recoleccion: las de DESTINO siguen en la lista para que reanudar no cambie la muestra.
    existentes = {p.name.split(".")[0] for p in (dir_original / "timelines").iterdir()}
    return sorted(set(ids) - existentes), len(existentes)


def bajar(match_id, clave):
    req = urllib.request.Request(URL.format(match_id), headers={"X-Riot-Token": clave, "User-Agent": "lol-early-game-analysis"})
    for intento in range(5):
        try:
            with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429:
                espera = int(e.headers.get("Retry-After", "10"))
                registrar(f"429, espero {espera} s")
                time.sleep(espera + 1)
                continue
            if e.code >= 500:
                time.sleep(5 * (intento + 1))
                continue
            return e.code, None
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5 * (intento + 1))
    return -1, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20000)
    ap.add_argument("--semilla", type=int, default=42)
    a = ap.parse_args()
    clave = os.environ.get("RIOT_API_KEY", "").strip()
    dir_original = os.environ.get("LOL_DATA_DIR")
    if not clave or not dir_original:
        print("Faltan RIOT_API_KEY o LOL_DATA_DIR.")
        return 2
    DESTINO.mkdir(parents=True, exist_ok=True)
    cands, ya = candidatas(Path(dir_original))
    # La seleccion se fija sobre todas las candidatas iniciales para que reanudar no cambie la muestra.
    rng = random.Random(a.semilla)
    objetivo = rng.sample(cands, min(a.n, len(cands)))
    registrar(f"inicio: {len(cands)} candidatas sin timeline, {ya} timelines existentes, objetivo {len(objetivo)}")
    ok = no_encontradas = otros = 0
    for i, mid in enumerate(objetivo, 1):
        ruta = DESTINO / f"{mid}.json.gz"
        if ruta.exists():
            ok += 1
            continue
        t0 = time.monotonic()
        estado, cuerpo = bajar(mid, clave)
        if estado == 200:
            tmp = ruta.with_suffix(".part")
            with gzip.open(tmp, "wb") as f:
                f.write(cuerpo)
            tmp.rename(ruta)
            ok += 1
        elif estado == 404:
            no_encontradas += 1
        elif estado in (401, 403):
            registrar(f"clave rechazada ({estado}); me detengo en {i - 1} de {len(objetivo)}")
            return 3
        else:
            otros += 1
        if i % 250 == 0:
            registrar(f"{i}/{len(objetivo)}: ok {ok}, 404 {no_encontradas}, otros {otros}")
        time.sleep(max(0.0, PAUSA_S - (time.monotonic() - t0)))
    registrar(f"fin: ok {ok}, 404 {no_encontradas}, otros {otros}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Verifica que una carpeta no contenga datos que no se deben publicar.

Uso: python src/verificar_privacidad.py <carpeta>

Revisa recursivamente los CSV (omite data/private/) y falla (exit 1) si encuentra:
- columnas prohibidas (puuid, riot_id, summoner*, match_id, ...), sin distinguir mayusculas;
- valores con forma de match id de Riot (LA1_<digitos>) o de PUUID (78 caracteres base64url);
- CSV bajo una carpeta `derived/` con columna `id_partida` (datos fila a fila);
- agregados en `derived/` con columna `n` y algun valor < 10 (celdas pequenas).
Solo revisa archivos .csv: si exportas agregados en otro formato (parquet, json, xlsx),
revisalos a mano o conviertelos a CSV antes de publicar.
Ejecutalo antes de cada publicacion.
"""
import csv
import math
import re
import sys
from pathlib import Path

PROHIBIDAS_EXACTAS = {"puuid", "riot_id", "riotidgamename", "riotidtagline", "gamename", "tagline",
                      "match_id", "gameid", "participantid"}
PROHIBIDAS_PREFIJO = ("summoner",)
RE_MATCH = re.compile(r"LA1_\d+")
RE_PUUID = re.compile(r"^[A-Za-z0-9_-]{78}$")
N_MINIMO = 10


def revisar_csv(ruta):
    problemas = []
    en_derived = "derived" in ruta.parts
    try:
        with open(ruta, newline="", encoding="utf-8") as f:
            lector = csv.reader(f)
            cabecera = next(lector, None)
            if cabecera is None:
                return problemas
            nombres = [c.strip().lower() for c in cabecera]
            for c in nombres:
                if c in PROHIBIDAS_EXACTAS or c.startswith(PROHIBIDAS_PREFIJO):
                    problemas.append(f"columna prohibida '{c}'")
            if en_derived and "id_partida" in nombres:
                problemas.append("agregado en derived/ con columna id_partida (fila a fila)")
            idx_n = nombres.index("n") if (en_derived and "n" in nombres) else None
            for num, fila in enumerate(lector, start=2):
                for v in fila:
                    if RE_MATCH.search(v):
                        problemas.append(f"linea {num}: valor con forma de match id")
                        break
                    if RE_PUUID.match(v.strip()):
                        problemas.append(f"linea {num}: valor con forma de PUUID")
                        break
                if idx_n is not None and idx_n < len(fila):
                    try:
                        valor_n = float(fila[idx_n])
                        if not math.isfinite(valor_n) or valor_n < N_MINIMO:
                            problemas.append(f"linea {num}: celda pequena n={fila[idx_n]} (< {N_MINIMO})")
                    except ValueError:
                        problemas.append(f"linea {num}: n no numerico '{fila[idx_n]}'")
                if len(problemas) > 20:
                    problemas.append("... (demasiados problemas, se corta el informe)")
                    break
    except (UnicodeDecodeError, OSError) as e:
        problemas.append(f"no se pudo leer: {e}")
    return problemas


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    raiz = Path(sys.argv[1])
    if not raiz.is_dir():
        print(f"No es una carpeta: {raiz}")
        return 2
    total = fallos = 0
    for ruta in sorted(raiz.rglob("*.csv")):
        if "private" in ruta.relative_to(raiz).parts or ruta.parts[-3:-1] == ("data", "private"):
            continue
        total += 1
        problemas = revisar_csv(ruta)
        if problemas:
            fallos += 1
            print(f"FALLA {ruta}")
            for p in problemas:
                print(f"  - {p}")
    print(f"Revisados {total} CSV; con problemas: {fallos}.")
    if fallos:
        print("RESULTADO: NO PUBLICAR")
        return 1
    print("RESULTADO: limpio")
    return 0


if __name__ == "__main__":
    sys.exit(main())

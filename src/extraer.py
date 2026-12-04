"""Extraccion: JSON de Riot (privados) -> DuckDB privado.

Entrada
    Variable de entorno LOL_DATA_DIR (o --datos) apuntando a la carpeta de datos crudos
    (contiene `matches/*.json.gz` y `timelines/*.json.gz`).
Salida (nunca se versiona; esta en .gitignore)
    data/private/lol.duckdb con las tablas `partidas`, `objetivos_equipo`, `estado_minuto`
    (esquema en docs/diccionario.md), `senales_tempranas`, `senales_control`, `exclusiones`,
    `conciliacion` y `verificaciones`.
    data/private/mapa_ids.csv  match_id de Riot -> id_partida. NO sale jamas de data/private/.
Reglas
    - Solo cola 420 (queueId) y duracion >= 300 s.
    - Una fila por partida (deduplicacion por matchId).
    - id_partida secuencial DESPUES de ordenar por matchId y barajar con semilla 42.
    - Cada exclusion queda registrada (criterio, cuantas, por que) en `exclusiones`.
    - Ninguna tabla lleva PUUID, Riot ID, nombres ni match_id.
    - Lineas de tiempo: se leen dos carpetas, `<datos>/timelines` (`muestra_original`, 2.820, no aleatoria)
      y `data/private/raw_extra/timelines` (`muestra_aleatoria`, semilla 42, descarga en curso).
      Cada partida con linea de tiempo lleva su origen en `partidas.origen_timeline` (NULL si no tiene).
      Un archivo incompleto o corrupto se ignora y se cuenta en `exclusiones`; si la misma partida esta
      en las dos carpetas gana la original.
    - `senales_tempranas` y `senales_control`: grano partida, diferencias azul - rojo de
      `participants[].challenges` (ver SENALES / CONTROL abajo y docs/diccionario.md).
Uso
    LOL_DATA_DIR=/ruta/a/data/raw python src/extraer.py
    python src/extraer.py --datos /ruta/a/data/raw --corte-mtime "2026-11-16 18:57:16" \\
        --salida data/private/lol_corte.duckdb      # control contra las tablas previas
    (con --corte-mtime no se leen las lineas de tiempo extra, salvo que se pase --timelines-extra)
"""
import argparse
import csv
import datetime as dt
import glob
import gzip
import json
import os
import random
import re
import sys
import time
from multiprocessing import Pool
from pathlib import Path

SEMILLA = 42
COLA_VALIDA = 420
DURACION_MIN_S = 300
RAIZ = Path(__file__).resolve().parent.parent
PRIVADO = RAIZ / "data" / "private"
TOLERANCIA_FRAME_MS = 1000  # un frame cuenta como "minuto k" si |timestamp - k*intervalo| <= esto
RE_PARCHE = re.compile(r"^(\d+)\.(\d+)")
LADOS = {100: "azul", 200: "rojo"}
OBJETIVO_NOMBRE = {"riftHerald": "herald"}  # el resto conserva su nombre en la API
ORIGEN_ORIGINAL, ORIGEN_ALEATORIA = "muestra_original", "muestra_aleatoria"
EXTRA_TIMELINES = PRIVADO / "raw_extra" / "timelines"

# Senales tempranas: (columna, clave en participants[].challenges, ventana minima en segundos).
# Valor del equipo = suma de sus 5 jugadores; la diferencia es azul - rojo. La diferencia es NULL si
# algun jugador de los 10 no trae la clave o si la partida duro menos que la ventana (el campo queda
# truncado). `n_<senal>` guarda cuantos de los 10 jugadores traen la clave, sin importar la duracion.
SENALES = [
    ("takedowns15", "takedownsFirstXMinutes", 900),            # kills + asistencias hasta el minuto 15 (verificado contra timelines)
    ("cs10", "laneMinionsFirst10Minutes", 600),                # subditos de linea al minuto 10
    ("jungla10", "jungleCsBefore10Minutes", 600),              # monstruos de jungla antes del minuto 10
    ("oro_exp_linea", "laningPhaseGoldExpAdvantage", 900),     # bandera 0/1 por jugador; momento exacto sin verificar
    ("oro_exp_temprano", "earlyLaningPhaseGoldExpAdvantage", 600),
    ("takedown_primera_torre", "takedownOnFirstTurret", 0),    # bandera 0/1 por jugador
]
# Banderas de equipo azul/rojo/NULL: (columna, clave, de donde sale). Valor 1 = azul, 0 = rojo.
BANDERAS = [
    ("primera_torre", "firstTurretKilled", "challenges"),      # bandera de equipo: 5 jugadores = 1
    ("primera_sangre", "firstBloodKill", "participante"),      # campo de primer nivel del participante
]
# Controles de fuga: NO son tempranas (maximos o totales de toda la partida). Azul - rojo; NULL si falta alguna.
CONTROL = [
    ("placas_torre", "turretPlatesTaken"),          # llega hasta el minuto 49: no es temprana
    ("oro_por_min", "goldPerMinute"),               # promedio de toda la partida (decimal)
    ("torres_takedown", "turretTakedowns"),         # estructuras de toda la partida
    ("solo_kills", "soloKills"),
    ("scuttle", "scuttleCrabKills"),
    ("max_ventaja_cs", "maxCsAdvantageOnLaneOpponent"),   # maximo de toda la partida (decimal)
    ("max_ventaja_nivel", "maxLevelLeadLaneOpponent"),
    ("quick_first_turret", "quickFirstTurret"),     # tempranas pero casi siempre 0 (sin informacion)
    ("aces15", "acesBefore15Minutes"),              # idem
]
CONTROL_REALES = {"oro_por_min", "max_ventaja_cs"}  # DOUBLE; el resto INTEGER


# ----------------------------------------------------------------------------- lectura

def _abrir(ruta):
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        return json.load(f)


def _num(v):
    """Numero o None (ausente, nulo, no finito o no numerico). Los booleanos cuentan como 0/1."""
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)) and v == v and abs(v) != float("inf"):
        return v
    return None


def _acumular(participantes, clave, de="challenges"):
    """(suma_azul, suma_rojo, n_con_dato) de un campo. Los jugadores sin valor no suman."""
    sa = sr = n = 0
    for p in participantes:
        v = _num((p.get("challenges") or {}).get(clave) if de == "challenges" else p.get(clave))
        if v is None:
            continue
        n += 1
        if p.get("teamId") == 100:
            sa += v
        else:
            sr += v
    return sa, sr, n


def leer_partida(ruta):
    """Lee un .json.gz de partida y devuelve solo lo necesario (sin PUUID ni nombres).

    Devuelve un dict con `ok=False` y `error` si el archivo no se puede leer. El campo
    `estructura_ok` indica si hay dos equipos {100, 200}, exactamente un ganador, banderas
    `first` booleanas y participantes 1-5 = azul / 6-10 = rojo.
    """
    r = {"archivo": os.path.basename(ruta), "ok": False}
    try:
        d = _abrir(ruta)
        info = d.get("info") or {}
        r["mtime"] = os.stat(ruta).st_mtime
        r["match_id"] = (d.get("metadata") or {}).get("matchId") or r["archivo"].replace(".json.gz", "")
        r["cola"] = info.get("queueId")
        r["duracion_s"] = info.get("gameDuration")
        r["inicio_ms"] = info.get("gameStartTimestamp")
        r["version"] = info.get("gameVersion") or ""
        equipos = {}
        estructura = True
        for t in info.get("teams") or []:
            objs = {}
            for k, v in (t.get("objectives") or {}).items():
                primero, cant = v.get("first"), v.get("kills")
                if not isinstance(primero, bool) or not isinstance(cant, int):
                    estructura = False
                    continue
                objs[k] = (primero, cant)
            equipos[t.get("teamId")] = {"win": t.get("win"), "objs": objs}
        if set(equipos) != {100, 200}:
            estructura = False
        elif sum(1 for e in equipos.values() if e["win"] is True) != 1 \
                or any(not isinstance(e["win"], bool) for e in equipos.values()):
            estructura = False
        partic = [(p.get("participantId"), p.get("teamId")) for p in info.get("participants") or []]
        if len(partic) != 10 or any((pid is None or tid is None or (pid <= 5) != (tid == 100)) for pid, tid in partic):
            estructura = False
        r["equipos"] = equipos
        r["estructura_ok"] = estructura
        ps = info.get("participants") or []
        r["sen"] = {c: _acumular(ps, k) for c, k, _ in SENALES}
        r["ban"] = {c: _acumular(ps, k, de) for c, k, de in BANDERAS}
        r["ctl"] = {c: _acumular(ps, k) for c, k in CONTROL}
        r["ok"] = True
    except Exception as e:  # archivo corrupto o con forma inesperada
        r["error"] = type(e).__name__
    return r


def leer_linea_de_tiempo(ruta):
    """Lee una linea de tiempo y devuelve el estado por minuto (azul menos rojo).

    Un frame cuenta como minuto k solo si su timestamp esta a <= 1 s de k*frameInterval:
    el ultimo frame de cada partida es parcial (cae en la duracion, no en un minuto entero) y
    se descarta. Asesinatos = eventos CHAMPION_KILL acumulados hasta ese frame; el kill se
    atribuye al equipo contrario al de la victima (`victimId`), asi tambien cuentan las
    ejecuciones sin `killerId` (torre/subdito). Atribuir por `killerId` coincide con los
    totales oficiales (`objectives.champion.kills`) en 2.380 de 2.820 partidas y por victima en 2.771.
    """
    r = {"archivo": os.path.basename(ruta), "ok": False}
    try:
        d = _abrir(ruta)
        info = d["info"]
        r["match_id"] = d["metadata"]["matchId"]
        intervalo = info.get("frameInterval") or 60000
        frames = info["frames"]
        filas, parciales, idx_parciales = [], 0, []
        ka = kr = ejecuciones = eventos = 0
        for idx, fr in enumerate(frames):
            for ev in fr.get("events") or []:
                if ev.get("type") == "CHAMPION_KILL":
                    eventos += 1
                    if not 1 <= ev.get("killerId", 0) <= 10:
                        ejecuciones += 1
                    v = ev.get("victimId", 0)
                    if 6 <= v <= 10:
                        ka += 1
                    elif 1 <= v <= 5:
                        kr += 1
            ts = fr["timestamp"]
            if abs(ts - idx * intervalo) > TOLERANCIA_FRAME_MS:
                parciales += 1
                idx_parciales.append(idx)
                continue
            pf = fr["participantFrames"]
            if any(str(i) not in pf for i in range(1, 11)):
                raise KeyError("participantFrames incompleto")
            s = {"a": [0, 0, 0], "r": [0, 0, 0]}
            for i in range(1, 11):
                p = pf[str(i)]
                lado = "a" if i <= 5 else "r"
                s[lado][0] += p["totalGold"]
                s[lado][1] += p["xp"]
                s[lado][2] += p["minionsKilled"] + p["jungleMinionsKilled"]
            filas.append((idx, s["a"][0] - s["r"][0], s["a"][1] - s["r"][1], s["a"][2] - s["r"][2],
                          ka - kr))
        r.update(filas=filas, parciales=parciales, idx_parciales=idx_parciales, ejecuciones=ejecuciones, eventos=eventos,
                 kills_azul=ka, kills_rojo=kr, n_frames=len(frames), ok=True)
    except Exception as e:
        r["error"] = type(e).__name__
    return r


# ----------------------------------------------------------------------------- construccion

def parche_de(version):
    m = RE_PARCHE.match(version or "")
    return f"{m.group(1)}.{m.group(2)}" if m else None


def construir_tablas(partidas, lineas, corte=None):
    """Aplica filtros, deduplica, baraja con SEMILLA, asigna id_partida y arma las tablas.

    Devuelve (tablas, exclusiones, conciliacion, mapa, verificaciones). Cada filtro cuenta solo
    lo que quita en ese paso, en el orden escrito aqui.
    """
    excl, concil = [], []
    orden = [0]

    def paso(nombre, cantidad):
        concil.append((len(concil) + 1, nombre, cantidad))

    def registrar_exclusion(etapa, criterio, cantidad, motivo):
        orden[0] += 1
        excl.append((orden[0], etapa, criterio, cantidad, motivo))

    paso("Archivos de partida encontrados", len(partidas))
    if corte is not None:
        fuera = [p for p in partidas if p.get("mtime", 0) > corte]
        partidas = [p for p in partidas if p.get("mtime", 0) <= corte]
        registrar_exclusion("partidas", "fuera del corte de fecha de modificacion", len(fuera),
                            "control: reproduce el conjunto de las tablas previas")
        paso("Dentro del corte de mtime", len(partidas))
    ilegibles = [p for p in partidas if not p["ok"]]
    registrar_exclusion("partidas", "archivo ilegible", len(ilegibles), "no se pudo abrir o parsear")
    partidas = [p for p in partidas if p["ok"]]
    paso("Leidas", len(partidas))

    vistos, unicas = set(), []
    for p in sorted(partidas, key=lambda x: (x["match_id"], x["archivo"])):
        if p["match_id"] in vistos:
            continue
        vistos.add(p["match_id"])
        unicas.append(p)
    registrar_exclusion("partidas", "matchId duplicado", len(partidas) - len(unicas),
                        "una fila por partida; se conserva el primer archivo en orden")
    partidas = unicas
    paso("Sin duplicados", len(partidas))

    n0 = len(partidas)
    partidas = [p for p in partidas if p["cola"] == COLA_VALIDA]
    registrar_exclusion("partidas", f"cola distinta de {COLA_VALIDA}", n0 - len(partidas),
                        "solo Solo/Duo clasificatoria (incluye archivos sin cola)")
    paso(f"Cola {COLA_VALIDA}", len(partidas))

    n0 = len(partidas)
    partidas = [p for p in partidas if isinstance(p["duracion_s"], (int, float)) and p["duracion_s"] >= DURACION_MIN_S]
    registrar_exclusion("partidas", f"duracion < {DURACION_MIN_S} s", n0 - len(partidas),
                        "remakes y abandonos tempranos; sin ventaja de minuto 5+ que medir")
    paso(f"Duracion >= {DURACION_MIN_S} s", len(partidas))

    n0 = len(partidas)
    partidas = [p for p in partidas if p["estructura_ok"]]
    registrar_exclusion("partidas", "estructura incompleta", n0 - len(partidas),
                        "sin dos equipos 100/200, un solo ganador, 'first' booleano o participantes 1-5/6-10")
    paso("Estructura valida (final)", len(partidas))

    # ---- numeracion: orden determinista por matchId, barajar con semilla, id 1..N
    ids = sorted(p["match_id"] for p in partidas)
    random.Random(SEMILLA).shuffle(ids)
    id_de = {mid: i for i, mid in enumerate(ids, start=1)}
    mapa = [(mid, i) for mid, i in sorted(id_de.items(), key=lambda kv: kv[1])]

    t_part, t_obj = [], []
    sin_parche = 0
    por_id = {}
    for p in partidas:
        i = id_de[p["match_id"]]
        por_id[p["match_id"]] = p
        fecha = (dt.datetime.fromtimestamp(p["inicio_ms"] / 1000, dt.timezone.utc).date()
                 if isinstance(p["inicio_ms"], (int, float)) else None)
        parche = parche_de(p["version"])
        sin_parche += parche is None
        t_part.append((i, fecha, parche, int(p["duracion_s"]), bool(p["equipos"][100]["win"]), "real"))
        for tid, lado in LADOS.items():
            for k, (primero, cant) in sorted(p["equipos"][tid]["objs"].items()):
                t_obj.append((i, lado, OBJETIVO_NOMBRE.get(k, k), primero, cant))
    t_part.sort()
    t_obj.sort(key=lambda r: (r[0], r[1], r[2]))

    # ---- senales tempranas y controles de fuga (grano partida, azul - rojo)
    t_sen, t_ctl = [], []
    nulos = {c: [0, 0] for c, _, _ in SENALES}          # [sin dato, duracion menor que la ventana]
    nulos_ban = {c: 0 for c, _, _ in BANDERAS}
    nulos_ctl = {c: 0 for c, _ in CONTROL}
    for p in partidas:
        i = id_de[p["match_id"]]
        fila = [i]
        ns = []
        for c, _, ventana in SENALES:
            sa, sr, n = p["sen"][c]
            ns.append(n)
            if n < 10:
                nulos[c][0] += 1
                fila.append(None)
            elif p["duracion_s"] < ventana:
                nulos[c][1] += 1
                fila.append(None)
            else:
                fila.append(int(round(sa - sr)))
        nb = []
        for c, _, _ in BANDERAS:
            sa, sr, n = p["ban"][c]
            nb.append(n)
            if n < 10 or (sa > 0) == (sr > 0):       # sin dato, nadie o los dos equipos
                nulos_ban[c] += 1
                fila.append(None)
            else:
                fila.append(1 if sa > 0 else 0)
        t_sen.append(tuple(fila) + tuple(ns) + tuple(nb))
        fc = [i]
        for c, _ in CONTROL:
            sa, sr, n = p["ctl"][c]
            if n < 10:
                nulos_ctl[c] += 1
                fc.append(None)
            else:
                d = sa - sr
                fc.append(round(d, 4) if c in CONTROL_REALES else int(round(d)))
        t_ctl.append(tuple(fc))
    t_sen.sort()
    t_ctl.sort()
    for c, _, ventana in SENALES:
        registrar_exclusion("senales_tempranas", f"dif_{c} NULL: algun jugador sin la clave", nulos[c][0],
                            "la diferencia azul - rojo exige los 10 jugadores")
        if ventana:
            registrar_exclusion("senales_tempranas", f"dif_{c} NULL: duracion < {ventana} s", nulos[c][1],
                                "la senal queda truncada antes de su ventana")
    for c, _, _ in BANDERAS:
        registrar_exclusion("senales_tempranas", f"{c} NULL: sin dato, nadie o los dos equipos", nulos_ban[c],
                            "1 = azul, 0 = rojo; solo con los 10 jugadores y un unico equipo")
    for c, _ in CONTROL:
        registrar_exclusion("senales_control", f"dif_{c} NULL: algun jugador sin la clave", nulos_ctl[c],
                            "la diferencia azul - rojo exige los 10 jugadores")

    # ---- lineas de tiempo
    t_est, verif = [], []
    paso("Archivos de linea de tiempo encontrados", len(lineas))
    for origen in (ORIGEN_ORIGINAL, ORIGEN_ALEATORIA):
        del_origen = [t for t in lineas if t.get("origen", ORIGEN_ORIGINAL) == origen]
        paso(f"  de ellos en {origen}", len(del_origen))
        malas = [t for t in del_origen if not t["ok"]]
        registrar_exclusion("lineas_de_tiempo", f"archivo ilegible o con participantFrames incompleto ({origen})",
                            len(malas), "incompleto/corrupto (p. ej. descarga en curso) o faltan participantes en un frame; se ignora")
    lineas = [t for t in lineas if t["ok"]]
    paso("Lineas de tiempo leidas", len(lineas))
    vistas, ut = set(), []
    prioridad = {ORIGEN_ORIGINAL: 0, ORIGEN_ALEATORIA: 1}
    for t in sorted(lineas, key=lambda x: (x["match_id"], prioridad[x.get("origen", ORIGEN_ORIGINAL)], x["archivo"])):
        if t["match_id"] in vistas:
            continue
        vistas.add(t["match_id"])
        ut.append(t)
    registrar_exclusion("lineas_de_tiempo", "matchId duplicado (dentro o entre carpetas)", len(lineas) - len(ut),
                        "una linea por partida; si esta en las dos carpetas gana la original")
    lineas = ut
    n0 = len(lineas)
    lineas = [t for t in lineas if t["match_id"] in id_de]
    registrar_exclusion("lineas_de_tiempo", "su partida no esta en el conjunto final", n0 - len(lineas),
                        "la partida fue excluida (cola, duracion, corte, estructura) o no existe")
    paso("Partidas con linea de tiempo", len(lineas))
    for origen in (ORIGEN_ORIGINAL, ORIGEN_ALEATORIA):
        paso(f"  con linea de tiempo en {origen}", sum(1 for t in lineas if t.get("origen", ORIGEN_ORIGINAL) == origen))
    origen_de = {id_de[t["match_id"]]: t.get("origen", ORIGEN_ORIGINAL) for t in lineas}
    t_part = [fila + (origen_de.get(fila[0]),) for fila in t_part]

    parciales = ejecuciones = eventos = mismatch_kills = comparables = 0
    parcial_en = {10: 0, 15: 0}
    for t in lineas:
        i = id_de[t["match_id"]]
        for (k, d_oro, d_xp, d_sub, d_ase) in t["filas"]:
            t_est.append((i, k, d_oro, d_xp, d_sub, d_ase))
        parciales += t["parciales"]
        for k in parcial_en:
            parcial_en[k] += k in t["idx_parciales"]
        ejecuciones += t["ejecuciones"]
        eventos += t["eventos"]
        objs = por_id[t["match_id"]]["equipos"]
        ca, cr = objs[100]["objs"].get("champion"), objs[200]["objs"].get("champion")
        if ca and cr:
            comparables += 1
            if (ca[1], cr[1]) != (t["kills_azul"], t["kills_rojo"]):
                mismatch_kills += 1
    t_est.sort()
    registrar_exclusion("frames", "frame parcial (no cae en minuto entero)", parciales,
                        "el ultimo frame cae en la duracion de la partida, no en un minuto exacto")
    verif.append(("CHAMPION_KILL sin killerId de jugador (ejecucion), atribuidos por victima", eventos, ejecuciones))
    verif.append(("asesinatos linea de tiempo = objetivos champion.kills", comparables, mismatch_kills))
    for k, v in parcial_en.items():
        verif.append((f"lineas de tiempo cuyo frame parcial cae en el indice {k} (descartado aqui; las tablas previas lo contaban como minuto {k})",
                      len(lineas), v))
    una_clave = sum(1 for p in partidas if set(p["equipos"][100]["objs"]) != set(p["equipos"][200]["objs"]))
    verif.append(("partidas con algun objetivo presente en un solo equipo (se conserva; las tablas previas lo trataban como ausente)",
                  len(partidas), una_clave))
    verif.append(("partidas finales sin parche reconocible", len(partidas), sin_parche))
    # senales: la bandera de primera torre / primera sangre debe coincidir con objetivos.*.first del equipo
    for col, objetivo in (("primera_torre", "tower"), ("primera_sangre", "champion")):
        comp = disc = 0
        for p in partidas:
            sa, sr, n = p["ban"][col]
            if n < 10 or (sa > 0) == (sr > 0):
                continue
            oa, orr = p["equipos"][100]["objs"].get(objetivo), p["equipos"][200]["objs"].get(objetivo)
            if not oa or not orr or oa[0] == orr[0]:
                continue
            comp += 1
            disc += (sa > 0) != oa[0]
        verif.append((f"{col} (challenges/participante) = objectives.{objetivo}.first del equipo azul", comp, disc))
    verif.append(("senales_tempranas: una fila por partida final", len(partidas), len(partidas) - len(t_sen)))
    verif.append(("senales_tempranas: dif con menos de 10 jugadores con dato (debe ser 0)", len(t_sen),
                  sum(1 for r in t_sen for j, (c, _, _) in enumerate(SENALES) if r[1 + j] is not None and r[9 + j] < 10)))
    verif.append(("partidas con origen_timeline = partidas con filas en estado_minuto", len(lineas),
                  len(set(origen_de)) - len({r[0] for r in t_est})))
    tablas = {"partidas": t_part, "objetivos_equipo": t_obj, "estado_minuto": t_est,
              "senales_tempranas": t_sen, "senales_control": t_ctl}
    return tablas, excl, concil, mapa, verif


def escribir(tablas, excl, concil, mapa, verif, salida):
    import duckdb
    import pandas as pd

    salida.parent.mkdir(parents=True, exist_ok=True)
    if salida.exists():
        salida.unlink()
    con = duckdb.connect(str(salida))
    defs = {
        "partidas": ("id_partida INTEGER, fecha DATE, parche VARCHAR, duracion_s INTEGER, "
                     "gana_azul BOOLEAN, fuente VARCHAR, origen_timeline VARCHAR",
                     ["id_partida", "fecha", "parche", "duracion_s", "gana_azul", "fuente", "origen_timeline"]),
        "objetivos_equipo": ("id_partida INTEGER, lado VARCHAR, objetivo VARCHAR, primero BOOLEAN, cantidad INTEGER",
                             ["id_partida", "lado", "objetivo", "primero", "cantidad"]),
        "estado_minuto": ("id_partida INTEGER, minuto INTEGER, dif_oro INTEGER, dif_xp INTEGER, "
                          "dif_subditos INTEGER, dif_asesinatos INTEGER",
                          ["id_partida", "minuto", "dif_oro", "dif_xp", "dif_subditos", "dif_asesinatos"]),
        "senales_tempranas": (
            "id_partida INTEGER NOT NULL, dif_takedowns15 INTEGER, dif_cs10 INTEGER, dif_jungla10 INTEGER, "
            "dif_oro_exp_linea INTEGER, dif_oro_exp_temprano INTEGER, dif_takedown_primera_torre INTEGER, "
            "primera_torre TINYINT, primera_sangre TINYINT, "
            "n_takedowns15 TINYINT NOT NULL, n_cs10 TINYINT NOT NULL, n_jungla10 TINYINT NOT NULL, "
            "n_oro_exp_linea TINYINT NOT NULL, n_oro_exp_temprano TINYINT NOT NULL, "
            "n_takedown_primera_torre TINYINT NOT NULL, n_primera_torre TINYINT NOT NULL, n_primera_sangre TINYINT NOT NULL",
            ["id_partida"] + [f"dif_{c}" for c, _, _ in SENALES] + [c for c, _, _ in BANDERAS]
            + [f"n_{c}" for c, _, _ in SENALES] + [f"n_{c}" for c, _, _ in BANDERAS]),
        "senales_control": (
            "id_partida INTEGER NOT NULL, " + ", ".join(
                f"dif_{c} {'DOUBLE' if c in CONTROL_REALES else 'INTEGER'}" for c, _ in CONTROL),
            ["id_partida"] + [f"dif_{c}" for c, _ in CONTROL]),
        "exclusiones": ("orden INTEGER, etapa VARCHAR, criterio VARCHAR, cantidad INTEGER, motivo VARCHAR",
                        ["orden", "etapa", "criterio", "cantidad", "motivo"]),
        "conciliacion": ("paso INTEGER, descripcion VARCHAR, cantidad INTEGER",
                         ["paso", "descripcion", "cantidad"]),
        "verificaciones": ("verificacion VARCHAR, evaluadas INTEGER, discrepancias INTEGER",
                           ["verificacion", "evaluadas", "discrepancias"]),
    }
    datos = {**tablas, "exclusiones": excl, "conciliacion": concil, "verificaciones": verif}
    for nombre, (ddl, cols) in defs.items():
        con.execute(f"CREATE TABLE {nombre} ({ddl})")
        df = pd.DataFrame(datos[nombre], columns=cols)
        con.register("df_tmp", df)
        con.execute(f"INSERT INTO {nombre} SELECT * FROM df_tmp")
        con.unregister("df_tmp")
    # unicidad por grano (sin llaves primarias para no encarecer la carga)
    for nombre, clave in [("partidas", "id_partida"), ("objetivos_equipo", "id_partida, lado, objetivo"),
                          ("estado_minuto", "id_partida, minuto"), ("senales_tempranas", "id_partida"),
                          ("senales_control", "id_partida")]:
        dup = con.execute(f"SELECT COUNT(*) FROM (SELECT {clave} FROM {nombre} GROUP BY ALL HAVING COUNT(*) > 1)").fetchone()[0]
        if dup:
            raise SystemExit(f"Grano roto en {nombre}: {dup} claves repetidas")
    con.close()
    ruta_mapa = salida.parent / ("mapa_ids.csv" if salida.name == "lol.duckdb" else f"mapa_ids_{salida.stem}.csv")
    with open(ruta_mapa, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["match_id", "id_partida"])
        w.writerows(mapa)
    return ruta_mapa


# ----------------------------------------------------------------------------- orquestacion

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", default=os.environ.get("LOL_DATA_DIR"), help="carpeta de datos crudos")
    ap.add_argument("--timelines-extra", default=None,
                    help=f"carpeta con lineas de tiempo de la muestra aleatoria (por defecto {EXTRA_TIMELINES}; "
                         "con --corte-mtime no se lee salvo que se indique)")
    ap.add_argument("--salida", default=str(PRIVADO / "lol.duckdb"))
    ap.add_argument("--corte-mtime", default=None,
                    help="'AAAA-MM-DD HH:MM:SS' hora local: solo archivos modificados hasta ahi (control puntual)")
    ap.add_argument("--procesos", type=int, default=os.cpu_count() or 1)
    a = ap.parse_args()
    if not a.datos:
        raise SystemExit("Define LOL_DATA_DIR (o --datos) con la ruta a la carpeta de datos crudos.")
    datos = Path(a.datos)
    salida = Path(a.salida)
    if PRIVADO.resolve() not in salida.resolve().parents:
        raise SystemExit("La salida debe quedar dentro de data/private/ (privada, fuera de git).")
    corte = time.mktime(time.strptime(a.corte_mtime, "%Y-%m-%d %H:%M:%S")) if a.corte_mtime else None
    rutas_p = sorted(glob.glob(str(datos / "matches" / "*.json.gz")))
    if a.timelines_extra:
        extra = Path(a.timelines_extra)
    else:
        extra = None if corte is not None else EXTRA_TIMELINES
    rutas_t = [(r, ORIGEN_ORIGINAL) for r in sorted(glob.glob(str(datos / "timelines" / "*.json.gz")))]
    if extra is not None:
        rutas_t += [(r, ORIGEN_ALEATORIA) for r in sorted(glob.glob(str(extra / "*.json.gz")))]
    if not rutas_p:
        raise SystemExit(f"No hay partidas en {datos / 'matches'}")
    t0 = time.time()
    with Pool(a.procesos) as pool:
        partidas = pool.map(leer_partida, rutas_p, chunksize=500)
        lineas = pool.map(leer_linea_de_tiempo, [r for r, _ in rutas_t], chunksize=50)
    for t, (_, origen) in zip(lineas, rutas_t):
        t["origen"] = origen
    print(f"Leidos {len(partidas)} partidas y {len(lineas)} lineas de tiempo en {time.time() - t0:.0f} s")
    tablas, excl, concil, mapa, verif = construir_tablas(partidas, lineas, corte)
    ruta_mapa = escribir(tablas, excl, concil, mapa, verif, salida)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import senales  # ajuste logit conjunto: tablas senales_puntaje y senales_modelo (numpy, sin scipy)
    print("\nModelo conjunto de senales (src/senales.py):")
    senales.ajustar_y_guardar(salida)
    print("\nConciliacion:")
    for paso, desc, n in concil:
        print(f"  {paso:>2}. {desc}: {n:,}")
    print("\nExclusiones:")
    for _, etapa, crit, n, motivo in excl:
        print(f"  [{etapa}] {crit}: {n:,}")
    print("\nVerificaciones:")
    for v, ev, dis in verif:
        print(f"  {v}: evaluadas {ev:,}, discrepancias {dis:,}")
    print(f"\nTablas: " + ", ".join(f"{k}={len(v):,}" for k, v in tablas.items()))
    print(f"Escrito {salida} y {ruta_mapa} (privados) en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    sys.exit(main())

"""Intervalos honestos para el caso LoL: bootstrap por bloques (las partidas comparten jugadores y dias).

Uso (desde la raiz del repositorio):
    LOL_DATA_DIR=<carpeta de datos crudos> python -I src/intervalos.py [--B 2000] [--recalcular]

Que calcula (todo con el mismo motor de remuestreo por pesos de bloque):
  * Poblacion `partidas` (cola 420, >= 300 s, las 181.722 de extraer.py; las senales de 15 min usan duracion >= 900 s):
      - AUC conjunto (logit con 8 senales tempranas, puntaje fuera de pliegue de 5 folds) y el de 5 senales;
      - AUC univariado de cada senal (diferencia azul - rojo);
      - tasa de victoria del lider por tramos (takedowns a 15 min; probabilidad del modelo conjunto).
  * Poblaciones `timelines_original` (las 2.820 de LOL_DATA_DIR/timelines) y `timelines_aleatoria` (las que haya en
    data/private/raw_extra/timelines): AUC del oro (azul - rojo) al minuto 10 y 15, tasa de victoria del lider por tramos
    de ventaja (los de sql/03_oro.sql + 3.000 o mas) y la diferencia aleatoria - original (remuestreo conjunto).
  * Esquemas de bloque: `iid` (cada partida un bloque), `dia`, `semana` (bloques de 7 dias desde la primera partida),
    `ancla100` y `ancla10`. Jugador ancla = el PUUID mas frecuente de la partida entre los de >= T partidas en las 181.722
    (T = 100 o 10); las partidas sin ancla son bloques de una partida. El ancla recoge solo UN jugador por partida, asi que
    es un piso del efecto de compartir jugadores, no un techo.
  * Bootstrap percentil 95 % con B remuestreos, semilla fija. Un esquema con < 30 bloques se marca `fiable = no` y no entra
  en el intervalo final, que es el mas ancho entre iid y los esquemas fiables. `cobertura_iid` = cobertura real del IC iid
  de 95 % si el error estandar verdadero es el del esquema elegido.

Privacidad: los PUUID y match_id solo se leen en memoria y en caches de data/private/ (git los ignora). A data/derived solo
salen agregados con n >= 10, sin ids. El motor no toca la base DuckDB ni extraer.py; deduce el origen de cada timeline por
la carpeta donde esta el archivo. Se puede correr con la descarga a medias: usa los archivos .json.gz completos que haya.
"""
import argparse
import glob
import gzip
import json
import math
import multiprocessing as mp
import os
import pickle
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
PRIV = RAIZ / "data" / "private"
DERIVED = RAIZ / "data" / "derived"
CACHE_PARTIDAS = PRIV / "intervalos_cache_partidas.pkl"
CACHE_TIMELINES = PRIV / "intervalos_cache_timelines.pkl"

# nombre de la senal -> (fuente, clave en la API). Todas son suma azul - suma rojo; NaN si algun participante no tiene el dato.
SENALES = {
    "dif_cs10": ("c", "laneMinionsFirst10Minutes"),
    "dif_jungla10": ("c", "jungleCsBefore10Minutes"),
    "dif_takedowns15": ("c", "takedownsFirstXMinutes"),
    "dif_oro_exp_linea": ("c", "laningPhaseGoldExpAdvantage"),
    "dif_oro_exp_temprano": ("c", "earlyLaningPhaseGoldExpAdvantage"),
    "dif_primera_torre": ("c", "firstTurretKilled"),
    "dif_takedown_primera_torre": ("c", "takedownOnFirstTurret"),
    "dif_primera_sangre": ("p", "firstBloodKill"),
}
BANDERAS = {"dif_primera_torre", "dif_primera_sangre"}  # banderas de equipo, misma regla que extraer.py
MODELOS = {  # nombre -> senales
    "modelo_8_senales": list(SENALES),
    "modelo_5_sin_torre_ni_sangre": ["dif_cs10", "dif_jungla10", "dif_takedowns15", "dif_oro_exp_linea",
                                     "dif_oro_exp_temprano"],
}
DURACION_15 = 900
MINUTOS = (10, 15)
TRAMOS_ORO = [(0, 1000), (1000, 2000), (2000, 3000), (3000, 5000), (5000, np.inf)]
TRAMOS_TD = [(1, 5), (5, 10), (10, 15), (15, 20), (20, np.inf)]
TRAMOS_P = [(0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.0001)]
ESQUEMAS = ["iid", "dia", "semana", "ancla100", "ancla10"]
MIN_BLOQUES = 30
N_MIN = 10


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ----------------------------------------------------------------------------- lectura (privada)

def leer_partida(ruta):
    try:
        with gzip.open(ruta, "rt", encoding="utf-8") as f:
            d = json.load(f)
        i = d["info"]
        if i.get("queueId") != 420 or (i.get("gameDuration") or 0) < 300:
            return {"estado": "excluida"}
        ps = i["participants"]
        azul = [p["teamId"] == 100 for p in ps]
        win = {t["teamId"]: t["win"] for t in i["teams"]}
        fila = {"estado": "ok", "mid": d["metadata"]["matchId"], "ts": i.get("gameStartTimestamp"),
                "dur": i["gameDuration"], "win": bool(win.get(100)), "puuid": [p.get("puuid") for p in ps]}
        for nombre, (fuente, k) in SENALES.items():
            v = [(p.get("challenges") or {}).get(k) if fuente == "c" else p.get(k) for p in ps]
            if any(x is None for x in v):
                fila[nombre] = np.nan
            elif nombre in BANDERAS:  # igual que extraer.py: +1 azul, -1 rojo; NaN si nadie o los dos equipos
                sa = sum(float(x) for x, a in zip(v, azul) if a)
                sr = sum(float(x) for x, a in zip(v, azul) if not a)
                fila[nombre] = np.nan if (sa > 0) == (sr > 0) else (1.0 if sa > 0 else -1.0)
            else:
                fila[nombre] = sum(float(x) for x, a in zip(v, azul) if a) - sum(float(x) for x, a in zip(v, azul) if not a)
        return fila
    except Exception as e:  # archivo corrupto o con forma inesperada
        return {"estado": "error", "tipo": type(e).__name__}


def cargar_partidas(datos, recalcular):
    rutas = sorted(glob.glob(str(Path(datos) / "matches" / "*.json.gz")))
    if CACHE_PARTIDAS.exists() and not recalcular:
        c = pickle.load(open(CACHE_PARTIDAS, "rb"))
        if c["n_archivos"] == len(rutas):
            log("partidas desde cache privada:", len(c["df"]))
            return c["df"], c["P"], c["resumen"]
    log("leyendo", len(rutas), "archivos de partidas")
    with Pool() as pool:
        filas = pool.map(leer_partida, rutas, chunksize=500)
    resumen = {"archivos": len(rutas), "excluidas": sum(f["estado"] == "excluida" for f in filas),
               "errores": sum(f["estado"] == "error" for f in filas)}
    filas = [f for f in filas if f["estado"] == "ok"]
    vistos, unicas = set(), []
    for f in filas:  # deduplica por match_id (igual que extraer.py: se queda la primera)
        if f["mid"] not in vistos:
            vistos.add(f["mid"])
            unicas.append(f)
    resumen["duplicadas"] = len(filas) - len(unicas)
    codigos, P = {}, np.full((len(unicas), 10), -1, dtype=np.int32)
    for r, f in enumerate(unicas):
        for j, p in enumerate(f["puuid"]):
            if p:
                P[r, j] = codigos.setdefault(p, len(codigos))
    df = pd.DataFrame({"mid": [f["mid"] for f in unicas], "ts": [f["ts"] for f in unicas],
                       "dur": [f["dur"] for f in unicas], "win": [f["win"] for f in unicas],
                       **{k: [f[k] for f in unicas] for k in SENALES}})
    resumen["validas"] = len(df)
    PRIV.mkdir(parents=True, exist_ok=True)
    pickle.dump({"n_archivos": len(rutas), "df": df, "P": P, "resumen": resumen}, open(CACHE_PARTIDAS, "wb"))
    return df, P, resumen


def leer_timeline(ruta):
    """Devuelve ('ok', match_id, {minuto: dif_oro}) o ('error', archivo, tipo). Un frame es el minuto k si |ts - k*intervalo| <= 1 s."""
    try:
        with gzip.open(ruta, "rt", encoding="utf-8") as f:
            d = json.load(f)
        info = d["info"]
        inter = info.get("frameInterval") or 60000
        out = {}
        for idx, fr in enumerate(info["frames"]):
            if idx in MINUTOS and abs(fr["timestamp"] - idx * inter) <= 1000:
                pf = fr["participantFrames"]
                out[idx] = sum(pf[str(k)]["totalGold"] for k in range(1, 6)) - sum(pf[str(k)]["totalGold"] for k in range(6, 11))
        return ("ok", d["metadata"]["matchId"], out)
    except Exception as e:
        return ("error", os.path.basename(ruta), type(e).__name__)


def cargar_timelines(carpeta, etiqueta):
    """Lee (con cache incremental en data/private) los .json.gz completos de una carpeta. Ignora .part y archivos corruptos."""
    rutas = sorted(glob.glob(str(Path(carpeta) / "*.json.gz")))
    cache = pickle.load(open(CACHE_TIMELINES, "rb")) if CACHE_TIMELINES.exists() else {}
    nuevas = []
    for r in rutas:
        st = os.stat(r)
        k = (etiqueta, os.path.basename(r))
        if k not in cache or cache[k][0] != (st.st_size, st.st_mtime):
            nuevas.append((r, k, (st.st_size, st.st_mtime)))
    if nuevas:
        with Pool() as pool:
            res = pool.map(leer_timeline, [r for r, _, _ in nuevas], chunksize=50)
        for (r, k, firma), x in zip(nuevas, res):
            cache[k] = (firma, x)
        pickle.dump(cache, open(CACHE_TIMELINES, "wb"))
    vistas = {(etiqueta, os.path.basename(r)) for r in rutas}
    ok = {}
    errores = 0
    for k in vistas:
        x = cache[k][1]
        if x[0] == "ok":
            ok[x[1]] = x[2]
        else:
            errores += 1
    return ok, len(rutas), errores


# ----------------------------------------------------------------------------- modelo

def irls(X, y, it=25):
    b = np.zeros(X.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-X @ b))
        W = p * (1 - p)
        b = b + np.linalg.solve((X * W[:, None]).T @ X + 1e-6 * np.eye(len(b)), X.T @ (y - p))
    return b


def puntaje_fuera_de_pliegue(X, y, pliegues=5):
    """Logit estandarizado, 5 folds por posicion (fila % 5): devuelve el logit predicho para cada fila fuera de su fold."""
    Z = np.column_stack([np.ones(len(X)), (X - X.mean(0)) / (X.std(0) + 1e-9)])
    f = np.arange(len(X)) % pliegues
    s = np.zeros(len(X))
    for i in range(pliegues):
        s[f == i] = Z[f == i] @ irls(Z[f != i], y[f != i])
    return s


# ----------------------------------------------------------------------------- estadisticos como funciones del peso por fila

def comp_auc(poblacion, nombre, score, y, rows):
    s = score[rows]
    yy = y[rows].astype(float)
    uniq, gid = np.unique(s, return_inverse=True)
    K = len(uniq)

    def fn(w):
        ww = w[rows]
        pos = np.bincount(gid, ww * yy, K)
        neg = np.bincount(gid, ww * (1 - yy), K)
        P, N = pos.sum(), neg.sum()
        if P <= 0 or N <= 0:
            return np.array([np.nan])
        return np.array([(pos * (np.cumsum(neg) - neg + 0.5 * neg)).sum() / (P * N)])

    return {"poblacion": poblacion, "estadistico": nombre, "tipo": "auc", "tipo_estimacion": "nivel", "rows": rows, "fn": fn, "etiquetas": [""],
            "n": np.array([len(rows)]), "exitos": np.array([np.nan])}


def comp_dif(poblacion, nombre, a, b):
    rows = np.union1d(a["rows"], b["rows"])
    return {"poblacion": poblacion, "estadistico": nombre, "tipo": "auc", "tipo_estimacion": "diferencia", "rows": rows,
            "fn": lambda w: a["fn"](w) - b["fn"](w), "etiquetas": [""],
            "n": np.array([len(rows)]), "exitos": np.array([np.nan])}


def comp_tasa(poblacion, nombre, gana, rows, mascaras, etiquetas):
    """Tasa de victoria del lider por tramo. `mascaras`: (len(rows), T) bool; `gana`: 0/1 sobre `rows`."""
    M = mascaras.astype(float)
    MG = M * gana[:, None]

    def fn(w):
        ww = w[rows]
        den = ww @ M
        return np.where(den > 0, (ww @ MG) / np.where(den > 0, den, 1.0), np.nan)

    return {"poblacion": poblacion, "estadistico": nombre, "tipo": "tasa", "tipo_estimacion": "nivel", "rows": rows, "fn": fn,
            "etiquetas": etiquetas, "n": M.sum(0).astype(int), "exitos": MG.sum(0).astype(int)}


def tramos_a_mascaras(valor, tramos):
    m = [(valor >= lo) & (valor < hi) for lo, hi in tramos]
    et = [f"{lo:g}-{hi:g}" if np.isfinite(hi) else f"{lo:g}+" for lo, hi in tramos]
    return m, et


# ----------------------------------------------------------------------------- bootstrap

POBLACIONES = {}  # llenado antes de crear el Pool (fork lo hereda)


def codigos_contiguos(clave):
    return pd.factorize(pd.Series(clave), sort=False)[0].astype(np.int64)


def bootstrap(tarea):
    pob, esquema, B, semilla = tarea
    P = POBLACIONES[pob]
    codes = P["codes"][esquema]
    G = int(codes.max()) + 1
    rng = np.random.default_rng(semilla)
    comps = P["comps"]
    out = [np.empty((B, len(c["etiquetas"]))) for c in comps]
    for b in range(B):
        w = np.bincount(rng.integers(0, G, G), minlength=G)[codes].astype(float)
        for j, c in enumerate(comps):
            out[j][b] = c["fn"](w)
    res = []
    for j, c in enumerate(comps):
        nb = len(np.unique(codes[c["rows"]]))
        lo = np.full(len(c["etiquetas"]), np.nan)
        hi = lo.copy()
        for t in range(len(c["etiquetas"])):
            v = out[j][:, t]
            if np.isnan(v).mean() <= 0.05:
                lo[t], hi[t] = np.nanpercentile(v, [2.5, 97.5])
        res.append({"n_bloques": nb, "lo": lo, "hi": hi, "sd": np.nanstd(out[j], axis=0)})
    return pob, esquema, res


# ----------------------------------------------------------------------------- ensamble

def esquemas_de_bloque(ts, P, conteo):
    """Codigos de bloque por esquema para las filas (partidas) con tiempos `ts` (ms) y matriz de jugadores P."""
    n = len(ts)
    dia = pd.to_datetime(pd.Series(ts).astype("int64"), unit="ms", utc=True).dt.floor("D")
    dias = ((dia - dia.min()) // pd.Timedelta(days=1)).to_numpy()
    out = {"iid": np.arange(n), "dia": codigos_contiguos(dias), "semana": codigos_contiguos(dias // 7)}
    C = np.where(P >= 0, conteo[np.maximum(P, 0)], 0)
    for T in (100, 10):
        CT = np.where(C >= T, C, 0)
        j = CT.argmax(1)
        tiene = CT[np.arange(n), j] > 0
        ancla = np.where(tiene, P[np.arange(n), j].astype(np.int64), -1 - np.arange(n))  # sin ancla: bloque propio
        out[f"ancla{T}"] = codigos_contiguos(ancla)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", default=os.environ.get("LOL_DATA_DIR"), help="carpeta de datos crudos")
    ap.add_argument("--timelines-extra", default=str(PRIV / "raw_extra" / "timelines"))
    ap.add_argument("--B", type=int, default=2000)
    ap.add_argument("--semilla", type=int, default=42)
    ap.add_argument("--recalcular", action="store_true", help="ignora la cache de partidas")
    ap.add_argument("--salida", default=str(DERIVED))
    a = ap.parse_args()
    if not a.datos:
        raise SystemExit("Define LOL_DATA_DIR (o --datos) con la ruta a la carpeta de datos crudos.")
    np.seterr(divide="ignore", invalid="ignore")  # celdas con ancho 0 (p. ej. 10 de 10) dan razon NaN, no error
    t0 = time.time()
    df, P, resumen = cargar_partidas(a.datos, a.recalcular)
    N = len(df)
    conteo = np.bincount(P[P >= 0].ravel())
    log("partidas validas", N, resumen)
    y = df["win"].to_numpy().astype(float)
    largo = (df["dur"].to_numpy() >= DURACION_15)
    bloques = esquemas_de_bloque(df["ts"].to_numpy(), P, conteo)
    log("bloques por esquema:", {k: int(v.max()) + 1 for k, v in bloques.items()})
    anclas = {T: int(((np.where(P >= 0, conteo[np.maximum(P, 0)], 0) >= T).any(1)).sum()) for T in (100, 10)}
    log("partidas con algun jugador de >= T partidas:", anclas)

    # ---- poblacion 1: 181.722 partidas
    comps = []
    X_all = {k: df[k].to_numpy() for k in SENALES}
    scores = {}
    for nombre, ks in MODELOS.items():
        X = np.column_stack([X_all[k] for k in ks])
        ok = largo & ~np.isnan(X).any(1)
        rows = np.where(ok)[0]
        s = np.full(N, np.nan)
        s[rows] = puntaje_fuera_de_pliegue(X[rows], y[rows])
        scores[nombre] = s
        comps.append(comp_auc("partidas", f"auc_cv_{nombre}", s, y, rows))
    for k in SENALES:  # AUC univariado de cada senal
        rows = np.where(largo & ~np.isnan(X_all[k]))[0]
        comps.append(comp_auc("partidas", f"auc_{k}", X_all[k], y, rows))
    # tasa de victoria del lider por tramos de takedowns a 15 min (sin empates)
    td = X_all["dif_takedowns15"]
    rows = np.where(largo & ~np.isnan(td) & (td != 0))[0]
    m, et = tramos_a_mascaras(np.abs(td[rows]), TRAMOS_TD)
    gana_lider = ((td[rows] > 0) == (y[rows] == 1)).astype(float)
    comps.append(comp_tasa("partidas", "tasa_lider_takedowns15", gana_lider, rows, np.column_stack(m), et))
    # tasa de victoria del favorito del modelo conjunto por tramos de probabilidad predicha
    s = scores["modelo_8_senales"]
    rows = np.where(~np.isnan(s))[0]
    pr = 1 / (1 + np.exp(-s[rows]))
    fav = np.maximum(pr, 1 - pr)
    m, et = tramos_a_mascaras(fav, TRAMOS_P)
    gana_fav = ((pr >= 0.5) == (y[rows] == 1)).astype(float)
    et = ["50-60", "60-70", "70-80", "80-90", "90+"]
    comps.append(comp_tasa("partidas", "tasa_favorito_modelo_8", gana_fav, rows, np.column_stack(m), et))
    POBLACIONES["partidas"] = {"comps": comps, "codes": bloques, "N": N}

    # ---- poblaciones 2 y 3: timelines originales y aleatorias (union, remuestreo conjunto)
    mid_a_fila = {m: i for i, m in enumerate(df["mid"])}
    orig, n_orig_arch, err_orig = cargar_timelines(Path(a.datos) / "timelines", "original")
    extra, n_extra_arch, err_extra = cargar_timelines(a.timelines_extra, "aleatoria")
    info_tl = {"original_archivos": n_orig_arch, "original_error": err_orig, "aleatoria_archivos": n_extra_arch,
               "aleatoria_error": err_extra}
    union = {}  # match_id -> (origen, dict minutos)
    for mid, v in orig.items():
        union[mid] = ("original", v)
    solapadas = 0
    for mid, v in extra.items():
        if mid in union:
            solapadas += 1
        else:
            union[mid] = ("aleatoria", v)
    fuera = [mid for mid in union if mid not in mid_a_fila]
    for mid in fuera:
        del union[mid]
    info_tl.update(solapadas=solapadas, fuera_de_las_validas=len(fuera), en_union=len(union))
    log("timelines:", info_tl)
    mids = sorted(union)
    fila_df = np.array([mid_a_fila[m] for m in mids])
    origen = np.array([union[m][0] for m in mids])
    U = len(mids)
    codes_u = {k: codigos_contiguos(v[fila_df]) if k != "iid" else np.arange(U) for k, v in bloques.items()}
    yu = y[fila_df]
    comps_u = []
    por_origen = {}
    for minuto in MINUTOS:
        oro = np.array([union[m][1].get(minuto, np.nan) for m in mids], dtype=float)
        for og in ("original", "aleatoria"):
            rows = np.where((origen == og) & ~np.isnan(oro))[0]
            if len(rows) < N_MIN:
                continue
            c = comp_auc(f"timelines_{og}", f"auc_oro_min{minuto}", oro, yu, rows)
            comps_u.append(c)
            por_origen[(og, minuto)] = c
            # tasa del lider por tramos de ventaja (sin empates) + tramo "3000 o mas"
            rl = np.where((origen == og) & ~np.isnan(oro) & (oro != 0))[0]
            m, et = tramos_a_mascaras(np.abs(oro[rl]), TRAMOS_ORO)
            et = ["0-1000", "1000-2000", "2000-3000", "3000-5000", "5000+"]
            m.append(np.abs(oro[rl]) >= 3000)
            et.append("3000+")
            gl = ((oro[rl] > 0) == (yu[rl] == 1)).astype(float)
            comps_u.append(comp_tasa(f"timelines_{og}", f"tasa_lider_oro_min{minuto}", gl, rl, np.column_stack(m), et))
        if (("original", minuto) in por_origen) and (("aleatoria", minuto) in por_origen):
            comps_u.append(comp_dif("timelines_aleatoria_menos_original", f"auc_oro_min{minuto}",
                                    por_origen[("aleatoria", minuto)], por_origen[("original", minuto)]))
    POBLACIONES["timelines"] = {"comps": comps_u, "codes": codes_u, "N": U}

    # ---- bootstrap por esquema (en paralelo, fork hereda POBLACIONES)
    tareas = [(pob, e, a.B, a.semilla + 100 * i + j) for i, pob in enumerate(POBLACIONES)
              for j, e in enumerate(ESQUEMAS) if POBLACIONES[pob]["comps"]]
    log("bootstrap:", len(tareas), "tareas, B =", a.B)
    with mp.get_context("fork").Pool(min(len(tareas), os.cpu_count() or 1)) as pool:
        resultados = pool.map(bootstrap, tareas, chunksize=1)
    R = {(pob, e): res for pob, e, res in resultados}

    # ---- tablas de salida (solo agregados, n >= 10)
    filas_auc, filas_tasa, filas_sesgo = [], [], []
    for pob, Pb in POBLACIONES.items():
        for j, c in enumerate(Pb["comps"]):
            punto = c["fn"](np.ones(Pb["N"]))
            for t, et in enumerate(c["etiquetas"]):
                if c["n"][t] < N_MIN:
                    continue
                anchos, fila_e = {}, {}
                for e in ESQUEMAS:
                    r = R[(pob, e)][j]
                    lo, hi = r["lo"][t], r["hi"][t]
                    ancho = hi - lo
                    anchos[e] = ancho
                    fila_e[e] = (r["n_bloques"], lo, hi, r["sd"][t])
                for e in ESQUEMAS:
                    nb, lo, hi, sd = fila_e[e]
                    ancho = anchos[e]
                    razon = ancho / anchos["iid"] if anchos["iid"] > 0 else np.nan
                    comun = {"poblacion": c["poblacion"], "tipo_estimacion": c["tipo_estimacion"],
                             "estadistico": c["estadistico"], "n": int(c["n"][t]),
                             "estimador": round(float(punto[t]), 4), "esquema": e, "n_bloques": nb,
                             "ic_bajo": round(float(lo), 4), "ic_alto": round(float(hi), 4), "ancho": round(float(ancho), 4),
                             "razon_ancho_vs_iid": round(float(razon), 3),
                             "fiable": "si" if (e == "iid" or nb >= MIN_BLOQUES) else "no"}
                    if c["tipo"] == "auc":
                        filas_auc.append(comun)
                    else:
                        comun = {**comun, "tramo": et, "victorias_lider": int(c["exitos"][t])}
                        filas_tasa.append(comun)
                # resumen: el intervalo mas ancho entre iid y los esquemas de bloque con >= 30 bloques
                candidatos = ["iid"] + [e for e in ESQUEMAS[1:] if fila_e[e][0] >= MIN_BLOQUES]
                mayor = max(candidatos, key=lambda e: anchos[e])
                resumen_f = {"poblacion": c["poblacion"], "tipo_estimacion": c["tipo_estimacion"],
                             "estadistico": c["estadistico"], "tramo": et, "n": int(c["n"][t]),
                             "estimador": round(float(punto[t]), 4), "ancho_iid": round(float(anchos["iid"]), 4)}
                for e in ESQUEMAS[1:]:
                    resumen_f[f"razon_{e}"] = round(float(anchos[e] / anchos["iid"]), 3) if anchos["iid"] > 0 else np.nan
                    resumen_f[f"bloques_{e}"] = fila_e[e][0]
                r_sd = fila_e[mayor][3] / fila_e["iid"][3]  # cociente de errores estandar del remuestreo
                resumen_f.update(
                    esquema_mayor=mayor, razon_mayor=round(float(anchos[mayor] / anchos["iid"]), 3) if anchos["iid"] > 0 else np.nan,
                    deff=round(float(r_sd ** 2), 3),
                    cobertura_iid=round(float(math.erf(1.96 / (r_sd * math.sqrt(2)))), 3) if np.isfinite(r_sd) and r_sd > 0 else np.nan,
                    razon_max_sensibilidad=round(float(max(anchos[e] for e in ESQUEMAS[1:]) / anchos["iid"]), 3) if anchos["iid"] > 0 else np.nan,
                    ic_bajo_final=round(float(fila_e[mayor][1]), 4), ic_alto_final=round(float(fila_e[mayor][2]), 4),
                    ic_bajo_iid=round(float(fila_e["iid"][1]), 4), ic_alto_iid=round(float(fila_e["iid"][2]), 4))
                filas_sesgo.append(resumen_f)
    salida = Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(filas_auc).to_csv(salida / "intervalos_auc.csv", index=False)
    pd.DataFrame(filas_tasa).to_csv(salida / "intervalos_winrate_tramos.csv", index=False)
    pd.DataFrame(filas_sesgo).to_csv(salida / "intervalos_sesgo.csv", index=False)
    log("escrito en", salida, "| filas:", len(filas_auc), len(filas_tasa), len(filas_sesgo))
    meta = {"partidas_validas": N, "partidas_con_ancla": anclas, "bloques": {k: int(v.max()) + 1 for k, v in bloques.items()},
            "timelines": info_tl, "B": a.B, "lectura": resumen, "segundos": round(time.time() - t0)}
    print("META", json.dumps(meta, default=int))


if __name__ == "__main__":
    sys.exit(main())

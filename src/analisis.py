"""Analisis: ejecuta las consultas de sql/ sobre el DuckDB privado, exporta agregados y concilia con las tablas previas.

Uso (desde la raiz del repositorio):
    python src/analisis.py                 # sql/00..06 -> data/derived/*.csv + modelo + control
    python src/analisis.py --sin-control   # omite la conciliacion contra las tablas previas
Requisitos: data/private/lol.duckdb (src/extraer.py). Para la conciliacion hace falta ademas
`data/private/lol_corte.duckdb` (extraer.py --corte-mtime ...) y la carpeta con las tablas
agregadas previas del autor (LOL_ORIGINAL_ANALYSIS, o `$LOL_DATA_DIR/../analysis`).

Cada consulta puede llevar una linea `-- salida: archivo.csv` justo antes de la sentencia: su
resultado se exporta a la carpeta de salida. Las demas SELECT se imprimen en pantalla.
Solo salen agregados: ninguna salida lleva id_partida y toda celda publicada tiene n >= 10.
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
SQL = RAIZ / "sql"
PRIVADO = RAIZ / "data" / "private"
DERIVADO = RAIZ / "data" / "derived"
MINUTOS_MODELO = (5, 10, 15, 20, 25)
FOLDS = 5


# ----------------------------------------------------------------------------- SQL

def sentencias(ruta):
    """Devuelve [(salida_o_None, texto_sql)] de un archivo .sql (comentarios `--`, ';' al final de linea)."""
    salida, actual, res = None, [], []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        s = linea.strip()
        if s.startswith("--"):
            if s.lower().startswith("-- salida:"):
                salida = s.split(":", 1)[1].strip()
            continue
        if not s and not actual:
            continue
        actual.append(linea)
        if s.endswith(";"):
            texto = "\n".join(actual).rstrip().rstrip(";")
            if texto.strip():
                res.append((salida, texto))
            salida, actual = None, []
    return res


def ejecutar_sql(con, carpeta_salida, archivos=None, imprimir=True, nombre_original=None):
    """Ejecuta los .sql en orden. Devuelve la lista de CSV escritos."""
    escritos = []
    carpeta_salida.mkdir(parents=True, exist_ok=True)
    for ruta in sorted(SQL.glob("[0-9][0-9]_*.sql")):
        if archivos and ruta.name not in archivos:
            continue
        if ruta.name.startswith("06_") and not nombre_original:
            print(f"-- {ruta.name}: omitido (no hay copia del agregado de calibracion del modelo previo)")
            continue
        if imprimir:
            print(f"\n=== {ruta.name}")
        for salida, texto in sentencias(ruta):
            if salida:
                destino = carpeta_salida / salida
                con.execute(f"COPY ({texto}) TO '{destino}' (HEADER, DELIMITER ',')")
                escritos.append(destino)
                if imprimir:
                    print(f"  -> {destino.relative_to(RAIZ) if RAIZ in destino.parents else destino}")
            elif texto.lstrip().upper().startswith(("SELECT", "WITH")):
                df = con.execute(texto).df()
                if imprimir:
                    print(df.head(40).to_string(index=False))
            else:
                con.execute(texto)
    return escritos


# ----------------------------------------------------------------------------- modelo

def ajustar_logit(X, y, iteraciones=50):
    """Regresion logistica por IRLS (Newton). X ya lleva la columna de unos. Devuelve (beta, covarianza)."""
    beta = np.zeros(X.shape[1])
    for _ in range(iteraciones):
        eta = np.clip(X @ beta, -30, 30)
        p = 1 / (1 + np.exp(-eta))
        w = p * (1 - p)
        H = X.T @ (X * w[:, None]) + 1e-8 * np.eye(X.shape[1])
        paso = np.linalg.solve(H, X.T @ (y - p))
        beta += paso
        if np.max(np.abs(paso)) < 1e-9:
            break
    p = 1 / (1 + np.exp(-np.clip(X @ beta, -30, 30)))
    H = X.T @ (X * (p * (1 - p))[:, None]) + 1e-8 * np.eye(X.shape[1])
    return beta, np.linalg.inv(H)


def auc(y, p):
    r = pd.Series(p).rank().to_numpy()
    n1 = int(y.sum())
    n0 = len(y) - n1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def modelo(con, carpeta_salida):
    """Logit gana_azul ~ ventaja al minuto m. Dos modelos: solo oro, y oro + xp + subditos + asesinatos.

    Evaluacion con 5 particiones fijas (id_partida % 5; los ids ya estan barajados con semilla 42).
    Asociacion, no causalidad: los coeficientes dicen cuanto se asocia la ventaja con ganar.
    """
    filas = []
    datos = con.execute("""
        SELECT e.minuto, e.id_partida, p.gana_azul::INT AS y, e.dif_oro / 1000.0 AS oro,
               e.dif_xp / 1000.0 AS xp, e.dif_subditos / 10.0 AS subditos, e.dif_asesinatos AS asesinatos
        FROM estado_minuto e JOIN partidas p ON p.id_partida = e.id_partida
        WHERE e.minuto IN (5, 10, 15, 20, 25)""").df()
    for m in MINUTOS_MODELO:
        d = datos[datos.minuto == m]
        y = d.y.to_numpy(float)
        for nombre, cols in (("solo_oro", ["oro"]), ("oro_xp_subditos_asesinatos", ["oro", "xp", "subditos", "asesinatos"])):
            X = np.column_stack([np.ones(len(d))] + [d[c].to_numpy(float) for c in cols])
            beta, cov = ajustar_logit(X, y)
            se = np.sqrt(np.diag(cov))
            pred = np.zeros(len(d))
            fold = (d.id_partida.to_numpy() % FOLDS)
            for k in range(FOLDS):
                tr, te = fold != k, fold == k
                b, _ = ajustar_logit(X[tr], y[tr])
                pred[te] = 1 / (1 + np.exp(-np.clip(X[te] @ b, -30, 30)))
            eps = 1e-12
            ll = float(-np.mean(y * np.log(pred + eps) + (1 - y) * np.log(1 - pred + eps)))
            filas.append({
                "minuto": m, "modelo": nombre, "n": len(d),
                "or_oro_por_1000": round(float(np.exp(beta[1])), 4),
                "or_ic_bajo": round(float(np.exp(beta[1] - 1.959964 * se[1])), 4),
                "or_ic_alto": round(float(np.exp(beta[1] + 1.959964 * se[1])), 4),
                "auc_cv": round(auc(y, pred), 4), "logloss_cv": round(ll, 4),
                "acierto_cv": round(float(np.mean((pred > 0.5) == (y == 1))), 4),
            })
    df = pd.DataFrame(filas)
    destino = carpeta_salida / "modelo_logit.csv"
    df.to_csv(destino, index=False)
    print("\n=== modelo logistico (gana_azul ~ ventaja azul - rojo; validacion cruzada de 5 particiones)")
    print(df.to_string(index=False))
    return df


# ----------------------------------------------------------------------------- control

def carpeta_original(arg):
    if arg:
        return Path(arg)
    if os.environ.get("LOL_ORIGINAL_ANALYSIS"):
        return Path(os.environ["LOL_ORIGINAL_ANALYSIS"])
    if os.environ.get("LOL_DATA_DIR"):
        return Path(os.environ["LOL_DATA_DIR"]).parent / "analysis"
    return None


def comparar(con_a, orig, etiqueta_a, destino=None):
    """Compara remontadas y objetivos de una base contra los CSV de las tablas previas. Devuelve (tabla, discrepancias)."""
    tmp = PRIVADO / "control_tmp"
    if tmp.exists():
        shutil.rmtree(tmp)
    ejecutar_sql(con_a, tmp, archivos={"00_macros.sql", "03_oro.sql", "05_objetivos.sql"}, imprimir=False)
    filas = []

    rem = pd.read_csv(orig / "remontadas.csv")
    rem["ventaja_hasta"] = rem["ventaja_hasta"].astype("float")
    mio = pd.read_csv(tmp / "oro_ventaja_victoria.csv")
    for _, r in rem.iterrows():
        m = mio[(mio.minuto == r.minuto) & (mio.ventaja_desde == r.ventaja_desde)]
        n_m, v_m = (int(m.n.iloc[0]), int(m.victorias_lider.iloc[0])) if len(m) else (0, 0)
        tramo = f"{int(r.ventaja_desde)}-{'' if pd.isna(r.ventaja_hasta) else int(r.ventaja_hasta)}"
        filas.append(("remontadas", f"min {int(r.minuto)} tramo {tramo}", "n", int(r.n), n_m))
        filas.append(("remontadas", f"min {int(r.minuto)} tramo {tramo}", "victorias_lider", int(r.victorias_lider), v_m))

    obj = pd.read_csv(orig / "objetivos.csv")
    obj = obj[obj.tipo == "objetivo"]
    mio_o = pd.read_csv(tmp / "objetivos_primero.csv")
    for _, r in obj.iterrows():
        nombre = "herald" if r.objetivo == "riftHerald" else r.objetivo
        m = mio_o[(mio_o.objetivo == nombre) & (mio_o.lado == r.lado)]
        n_m, v_m = (int(m.n.iloc[0]), int(m.victorias.iloc[0])) if len(m) else (0, 0)
        filas.append(("objetivos", f"{nombre} / {r.lado}", "n", int(r.n), n_m))
        filas.append(("objetivos", f"{nombre} / {r.lado}", "victorias", int(r.victorias), v_m))

    t = pd.DataFrame(filas, columns=["tabla", "celda", "medida", "cifra_original", f"cifra_{etiqueta_a}"])
    t["diferencia"] = t[f"cifra_{etiqueta_a}"] - t["cifra_original"]
    shutil.rmtree(tmp)
    if destino is not None:
        t.to_csv(destino, index=False)
    return t


def control(orig, db_corte):
    print("\n=== CONTROL contra las tablas previas")
    res = {}
    con = duckdb.connect(str(db_corte), read_only=True)
    t = comparar(con, orig, "corte")
    con.close()
    malas = t[t.diferencia != 0]
    print(f"[corte mtime <= 2026-11-16 18:57:16] celdas comparadas: {len(t)}; con diferencia: {len(malas)}")
    if len(malas):
        print(malas.to_string(index=False))
    # cada diferencia debe quedar explicada por una verificacion registrada en la extraccion
    v = duckdb.connect(str(db_corte), read_only=True).execute(
        "SELECT verificacion, discrepancias FROM verificaciones").df().set_index("verificacion").discrepancias
    p10 = int(v[v.index.str.contains("indice 10")].iloc[0])
    p15 = int(v[v.index.str.contains("indice 15")].iloc[0])
    una = int(v[v.index.str.contains("solo equipo")].iloc[0])
    n_ = t[t.medida == "n"]
    esperado = {("remontadas", 10): -p10, ("remontadas", 15): -p15, ("objetivos", "atakhan"): una}
    real = {("remontadas", 10): int(n_[(n_.tabla == "remontadas") & n_.celda.str.startswith("min 10")].diferencia.sum()),
            ("remontadas", 15): int(n_[(n_.tabla == "remontadas") & n_.celda.str.startswith("min 15")].diferencia.sum()),
            ("objetivos", "atakhan"): int(n_[(n_.tabla == "objetivos") & (n_.celda == "atakhan / total")].diferencia.sum())}
    resto = t[(t.diferencia != 0) & ~((t.tabla == "objetivos") & t.celda.str.startswith("atakhan")) & (t.tabla != "remontadas")]
    print("Explicacion de las diferencias del corte (esperado segun verificaciones de la extraccion vs medido):")
    for k in esperado:
        print(f"  {k}: esperado {esperado[k]:+d}, medido {real[k]:+d} -> {'EXPLICADO' if esperado[k] == real[k] else 'NO EXPLICADO'}")
    print(f"  otras celdas de objetivos con diferencia: {len(resto)}")
    res["corte"] = t
    con = duckdb.connect(str(PRIVADO / "lol.duckdb"), read_only=True)
    t2 = comparar(con, orig, "actual", DERIVADO / "conciliacion_original.csv")
    con.close()
    malas2 = t2[t2.diferencia != 0]
    print(f"[conjunto completo actual] celdas comparadas: {len(t2)}; con diferencia: {len(malas2)}")
    for tabla in ("remontadas", "objetivos"):
        s = t2[(t2.tabla == tabla) & (t2.medida == "n")]
        print(f"  {tabla}: diferencia total en n = {int(s.diferencia.sum()):+,} sobre {int(s.cifra_original.sum()):,}"
              f" ({100 * s.diferencia.sum() / max(1, s.cifra_original.sum()):+.2f} %)")
    print("Objetivos tempranos (n total: original / corte / conjunto actual):")
    for o in ("champion", "tower", "dragon", "herald"):
        c = f"{o} / total"
        orig_n = int(t[(t.celda == c) & (t.medida == "n")].cifra_original.iloc[0])
        corte_n = int(t[(t.celda == c) & (t.medida == "n")].cifra_corte.iloc[0])
        act_n = int(t2[(t2.celda == c) & (t2.medida == "n")].cifra_actual.iloc[0])
        print(f"  {o}: {orig_n:,} / {corte_n:,} / {act_n:,} ({100 * (act_n - orig_n) / orig_n:+.2f} %)")
    res["actual"] = t2
    return res


# ----------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default=str(PRIVADO / "lol.duckdb"))
    ap.add_argument("--db-corte", default=str(PRIVADO / "lol_corte.duckdb"))
    ap.add_argument("--salida", default=str(DERIVADO))
    ap.add_argument("--original", default=None, help="carpeta con las tablas agregadas previas")
    ap.add_argument("--sin-control", action="store_true")
    a = ap.parse_args()
    db = Path(a.db)
    if not db.exists():
        raise SystemExit(f"No existe {db}: ejecuta primero src/extraer.py")
    salida = Path(a.salida)
    orig = carpeta_original(a.original)
    con = duckdb.connect(str(db), read_only=True)

    copia = None
    if orig and (orig / "calibracion_15.csv").exists():
        salida.mkdir(parents=True, exist_ok=True)
        copia = salida / "calibracion_15_original.csv"
        shutil.copyfile(orig / "calibracion_15.csv", copia)
        con.execute(f"CREATE OR REPLACE TEMP VIEW calibracion_15_original AS SELECT * FROM read_csv('{copia}')")
    ejecutar_sql(con, salida, nombre_original=copia)
    modelo(con, salida)
    con.close()

    if not a.sin_control:
        if not orig or not Path(a.db_corte).exists():
            print("\nControl omitido: falta la carpeta de tablas previas o data/private/lol_corte.duckdb")
        else:
            control(orig, Path(a.db_corte))


if __name__ == "__main__":
    sys.exit(main())

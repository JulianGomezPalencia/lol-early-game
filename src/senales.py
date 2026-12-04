"""Modelo conjunto de senales tempranas (insumo de sql/07_senales.sql).

Lee `senales_tempranas` y `partidas` del DuckDB privado, ajusta una regresion logistica
`gana_azul ~ senales` y guarda en la misma base, sin tocar las otras tablas:
    senales_puntaje (id_partida, modelo, puntaje)  probabilidad predicha FUERA DE MUESTRA (5 particiones, id_partida % 5)
    senales_modelo  (modelo, variable, coef_estandarizado, media, desviacion, n)  ajuste con todas las partidas
Tres modelos, todos sobre la misma poblacion comun (duracion >= 900 s y las 8 senales con dato):
    conjunto_8          las 8 senales tempranas
    sin_torre_sangre    takedowns15, cs10, jungla10, oro_exp_linea, oro_exp_temprano
    solo_cs_jungla      cs10, jungla10
Es asociacion, no causa. Se llama desde src/extraer.py al final de la corrida; tambien sirve solo:
    python src/senales.py [--db data/private/lol.duckdb]
Solo usa numpy, pandas y duckdb.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
DURACION_COMUN_S = 900   # las senales de 15 min quedan truncadas en partidas mas cortas
FOLDS = 5
TODAS = ["dif_takedowns15", "dif_cs10", "dif_jungla10", "dif_oro_exp_linea", "dif_oro_exp_temprano",
         "dif_takedown_primera_torre", "primera_torre", "primera_sangre"]
MODELOS = {
    "conjunto_8": TODAS,
    "sin_torre_sangre": ["dif_takedowns15", "dif_cs10", "dif_jungla10", "dif_oro_exp_linea", "dif_oro_exp_temprano"],
    "solo_cs_jungla": ["dif_cs10", "dif_jungla10"],
}


def ajustar_logit(X, y, iteraciones=50):
    """Regresion logistica por IRLS (Newton). X ya lleva la columna de unos. Devuelve beta."""
    beta = np.zeros(X.shape[1])
    for _ in range(iteraciones):
        p = 1 / (1 + np.exp(-np.clip(X @ beta, -30, 30)))
        H = X.T @ (X * (p * (1 - p))[:, None]) + 1e-8 * np.eye(X.shape[1])
        paso = np.linalg.solve(H, X.T @ (y - p))
        beta += paso
        if np.max(np.abs(paso)) < 1e-9:
            break
    return beta


def auc(y, p):
    """AUC de Mann-Whitney con rangos promedio para los empates (sin scipy)."""
    r = pd.Series(p).rank().to_numpy()
    n1 = int(y.sum())
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(y) - n1)))


def poblacion(con):
    """Partidas con duracion >= 900 s y las 8 senales con dato (poblacion comun)."""
    cond = " AND ".join(f"s.{c} IS NOT NULL" for c in TODAS)
    return con.execute(f"""
        SELECT s.id_partida, p.gana_azul::INT AS y, {', '.join('s.' + c for c in TODAS)}
        FROM senales_tempranas s JOIN partidas p USING (id_partida)
        WHERE p.duracion_s >= {DURACION_COMUN_S} AND {cond}
        ORDER BY s.id_partida""").df()


def puntajes(d, columnas, folds=FOLDS):
    """(puntaje fuera de muestra, coeficientes estandarizados del ajuste completo, media, desviacion)."""
    X = d[columnas].to_numpy(float)
    y = d["y"].to_numpy(float)
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1.0
    Z = np.column_stack([np.ones(len(d)), (X - mu) / sd])
    fold = d["id_partida"].to_numpy() % folds
    pred = np.zeros(len(d))
    for k in range(folds):
        b = ajustar_logit(Z[fold != k], y[fold != k])
        pred[fold == k] = 1 / (1 + np.exp(-np.clip(Z[fold == k] @ b, -30, 30)))
    return pred, ajustar_logit(Z, y), mu, sd


def ajustar_y_guardar(ruta_db, imprimir=True):
    import duckdb
    con = duckdb.connect(str(ruta_db))
    d = poblacion(con)
    y = d["y"].to_numpy()
    punt, coef = [], []
    for nombre, cols in MODELOS.items():
        pred, beta, mu, sd = puntajes(d, cols)
        punt.append(pd.DataFrame({"id_partida": d["id_partida"], "modelo": nombre, "puntaje": pred}))
        coef.append(pd.DataFrame({"modelo": nombre, "variable": ["(intercepto)"] + cols, "coef_estandarizado": beta,
                                  "media": np.r_[np.nan, mu], "desviacion": np.r_[np.nan, sd], "n": len(d)}))
        if imprimir:
            print(f"  {nombre}: n = {len(d):,}, AUC fuera de muestra = {auc(y, pred):.4f}")
    punt = pd.concat(punt, ignore_index=True)
    coef = pd.concat(coef, ignore_index=True)
    con.execute("DROP TABLE IF EXISTS senales_puntaje")
    con.execute("DROP TABLE IF EXISTS senales_modelo")
    con.execute("CREATE TABLE senales_puntaje (id_partida INTEGER NOT NULL, modelo VARCHAR NOT NULL, puntaje DOUBLE NOT NULL)")
    con.execute("CREATE TABLE senales_modelo (modelo VARCHAR NOT NULL, variable VARCHAR NOT NULL, "
                "coef_estandarizado DOUBLE, media DOUBLE, desviacion DOUBLE, n INTEGER)")
    con.register("punt_tmp", punt)
    con.execute("INSERT INTO senales_puntaje SELECT * FROM punt_tmp")
    con.register("coef_tmp", coef)
    con.execute("INSERT INTO senales_modelo SELECT * FROM coef_tmp")
    con.close()
    return len(d)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default=str(RAIZ / "data" / "private" / "lol.duckdb"))
    a = ap.parse_args()
    print(f"Modelo conjunto de senales sobre {a.db}")
    ajustar_y_guardar(a.db)

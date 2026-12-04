"""Exporta los agregados publicos de data/derived/ a un Excel para Tableau Public.

Uso (desde la raiz del repositorio):
    python -I src/exportar_tableau.py

Solo lee data/derived/ (agregados con n >= 10, sin ids de Riot) y escribe
tableau/lol_early_game.xlsx con una hoja por grafico del dashboard. Las etiquetas
van en ingles porque el dashboard se publica en ingles.
"""
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
DERIVED = RAIZ / "data" / "derived"
SALIDA = RAIZ / "tableau" / "lol_early_game.xlsx"

OBJETIVOS = {"tower": "First tower", "herald": "Rift Herald", "dragon": "Dragon", "champion": "First kill",
             "baron": "Baron", "inhibitor": "Inhibitor", "horde": "Voidgrubs", "atakhan": "Atakhan"}
SENALES = {
    "modelo_conjunto_8": ("All eight together", "Model"),
    "modelo_sin_torre_sangre": ("Without first tower, first blood", "Model"),
    "modelo_solo_cs_jungla": ("Lane minions and jungle only", "Model"),
    "takedowns15": ("Takedowns to minute 15", "Single signal"),
    "oro_exp_linea": ("Laning-phase gold+XP advantage", "Single signal"),
    "takedown_primera_torre": ("Takedowns at first tower", "Single signal"),
    "primera_torre": ("First tower", "Single signal"),
    "cs10": ("Lane minions at minute 10", "Single signal"),
    "oro_exp_temprano": ("Early gold+XP advantage", "Single signal"),
    "jungla10": ("Jungle at minute 10", "Single signal"),
    "primera_sangre": ("First blood", "Single signal"),
}


def pct(k, n):
    # Porcentajes desde los conteos, no desde las tasas del CSV (ya redondeadas a 4 decimales):
    # asi se evita el doble redondeo (p. ej. 0,8055 -> 80,6 cuando 16.847/20.916 = 80,5 %).
    k, n = np.asarray(k, float), np.asarray(n, float)
    z = 1.959963984540054
    p = k / n
    centro = (p + z**2 / (2 * n)) / (1 + z**2 / n)
    medio = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / (1 + z**2 / n)
    r = lambda v: np.round(100 * v, 1)
    return r(p), r(centro - medio), r(centro + medio)


def etiqueta(desde, hasta):
    # Etiquetas que Tableau ordena bien de forma alfabetica: digitos primero, "At least" al final.
    k = lambda v: f"{v / 1000:g}"
    if pd.isna(hasta):
        return f"At least {k(desde)}k"
    return f"{k(desde)}–{k(hasta)}k"


def tramos(nombre, desde, hasta, conteo, pref):
    d = pd.read_csv(DERIVED / nombre)
    tasa_, bajo, alto = pct(d[conteo], d["n"])
    return pd.DataFrame({
        "Key": 1,
        f"{pref} minute": [f"{m:02d} min" for m in d["minuto"]],
        f"{pref} band": [etiqueta(a, b) for a, b in zip(d[desde], d[hasta])],
        f"{pref} matches": d["n"],
        f"{pref} count": d[conteo],
        f"{pref} rate (%)": tasa_,
        f"{pref} CI low (%)": bajo,
        f"{pref} CI high (%)": alto,
    })


def main():
    # Cada hoja comparte solo la columna Key (= 1), para que Tableau las relacione sin mezclar campos.
    oro = tramos("oro_ventaja_victoria.csv", "ventaja_desde", "ventaja_hasta", "victorias_lider", "Lead")
    rem = tramos("remontadas_por_deficit.csv", "desventaja_desde", "desventaja_hasta", "remontadas", "Comeback")
    rem = rem[rem["Comeback minute"] != "10 min"]  # el minuto 10 usa otros tramos (5k+); se muestran 15 a 30

    o = pd.read_csv(DERIVED / "objetivos_primero.csv")
    o = o[o["lado"] == "total"]
    t, b, h = pct(o["victorias"], o["n"])
    obj = pd.DataFrame({"Key": 1, "Objective": o["objetivo"].map(OBJETIVOS), "Objective matches": o["n"],
                        "Win rate if taken first (%)": t, "Objective CI low (%)": b, "Objective CI high (%)": h})

    a = pd.read_csv(DERIVED / "objetivos_acumulados.csv")
    t, b, h = pct(a["victorias_azul"], a["n"])
    acu = pd.DataFrame({"Key": 1, "Early firsts taken by blue": [f"{v} of 4" for v in a["primeros_del_azul"]],
                        "Stacked matches": a["n"], "Blue win rate (%)": t,
                        "Stacked CI low (%)": b, "Stacked CI high (%)": h})

    s = pd.read_csv(DERIVED / "senales_auc.csv")
    sen = pd.DataFrame({"Key": 1, "Signal": s["senal"].map(lambda k: SENALES[k][0]),
                        "Signal kind": s["senal"].map(lambda k: SENALES[k][1]),
                        "Signal matches": s["n_comun"], "AUC": s["auc_comun"].round(3)})

    hojas = {"gold_lead": oro, "comebacks": rem, "first_objectives": obj, "stacked_firsts": acu, "early_signals": sen}
    for nombre, df in hojas.items():
        assert df.notna().all().all(), nombre
        n = [c for c in df if c.endswith("matches")][0]
        assert (df[n] >= 10).all(), nombre  # regla de publicacion: n >= 10
    SALIDA.parent.mkdir(exist_ok=True)
    with pd.ExcelWriter(SALIDA) as w:
        for nombre, df in hojas.items():
            df.to_excel(w, sheet_name=nombre, index=False)
    print("escrito", SALIDA.relative_to(RAIZ), {k: len(v) for k, v in hojas.items()})


if __name__ == "__main__":
    main()

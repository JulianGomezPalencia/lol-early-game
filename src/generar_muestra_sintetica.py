"""Genera una muestra SINTETICA con el esquema de docs/diccionario.md.

Solo biblioteca estandar. Semilla fija (42): cada corrida produce archivos identicos.
NO lee los datos reales ni se ajusta a ellos; los numeros no significan nada sobre
partidas reales. Proceso juguete (arbitrario):

1. Cada partida tiene una fuerza latente `s` ~ Normal(0, 1) a favor del lado azul.
2. dif_oro por minuto = caminata aleatoria con deriva proporcional a `s`;
   dif_xp, dif_subditos y dif_asesinatos se derivan de ella con ruido.
3. P(gana azul) = logistica(dif_oro al final / 4000 + 0.5 * s).
4. Objetivos: cantidades al azar sesgadas por quien gana; `primero` va al lado con mas.
5. Solo ~15 % de las partidas tienen `estado_minuto` (como las lineas de tiempo reales); su
   `origen_timeline` alterna entre las dos muestras reales y queda vacio en las demas.
"""
import csv
import math
import random
from pathlib import Path

N_PARTIDAS = 500
SEMILLA = 42
FRAC_CON_LINEA = 0.15
MAX_MINUTO = 30
OBJETIVOS = ["champion", "tower", "dragon", "herald", "baron", "inhibitor", "horde"]
MAX_CANT = {"champion": 30, "tower": 11, "dragon": 4, "herald": 2, "baron": 2, "inhibitor": 3, "horde": 6}

SALIDA = Path(__file__).resolve().parent.parent / "data" / "sample"


def logistica(x):
    return 1.0 / (1.0 + math.exp(-x))


def generar():
    rng = random.Random(SEMILLA)
    partidas, objetivos, estados = [], [], []
    for i in range(1, N_PARTIDAS + 1):
        s = rng.gauss(0, 1)
        duracion = int(max(310, rng.gauss(1850, 300)))
        mes, dia = rng.randint(1, 12), rng.randint(1, 28)
        parche = rng.choice(["14.1", "14.2", "14.3", "14.4"])
        # caminata de oro
        n_min = min(duracion // 60, MAX_MINUTO)
        oro = 0.0
        serie = []
        for m in range(n_min + 1):
            if m > 0:
                oro += s * 90 + rng.gauss(0, 350)
            serie.append(oro)
        p = logistica(serie[-1] / 4000 + 0.5 * s)
        gana_azul = rng.random() < p
        fila = [i, f"2024-{mes:02d}-{dia:02d}", parche, duracion, str(gana_azul).lower(), "sintetico", ""]
        partidas.append(fila)

        # objetivos: ventaja de quien gana
        sesgo = 0.6 if gana_azul else 0.4
        for obj in OBJETIVOS:
            tope = MAX_CANT[obj]
            ca = sum(rng.random() < sesgo for _ in range(tope)) // 2 if obj != "champion" else int(rng.gauss(10 + 4 * (sesgo - 0.5) * 10, 3))
            cr = sum(rng.random() < (1 - sesgo) for _ in range(tope)) // 2 if obj != "champion" else int(rng.gauss(10 - 4 * (sesgo - 0.5) * 10, 3))
            ca, cr = max(0, ca), max(0, cr)
            if ca == cr:
                azul_primero = rng.random() < 0.5
            else:
                azul_primero = ca > cr
            hay = ca + cr > 0
            for lado, cant, prim in (("azul", ca, azul_primero), ("rojo", cr, not azul_primero)):
                objetivos.append([i, lado, obj, str(bool(prim and hay)).lower(), cant])

        # linea de tiempo solo para una fraccion
        if rng.random() < FRAC_CON_LINEA:
            fila[-1] = "muestra_original" if i % 4 == 0 else "muestra_aleatoria"
            xp = kills = subd = 0.0
            for m, g in enumerate(serie):
                xp = g * 0.8 + rng.gauss(0, 200)
                subd = g / 25 + rng.gauss(0, 4)
                kills = round(g / 700 + rng.gauss(0, 0.8))
                estados.append([i, m, round(g), round(xp), round(subd), int(kills)])
    return partidas, objetivos, estados


def escribir(nombre, cabecera, filas):
    with open(SALIDA / nombre, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cabecera)
        w.writerows(filas)


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    partidas, objetivos, estados = generar()
    escribir("partidas.csv", ["id_partida", "fecha", "parche", "duracion_s", "gana_azul", "fuente", "origen_timeline"], partidas)
    escribir("objetivos_equipo.csv", ["id_partida", "lado", "objetivo", "primero", "cantidad"], objetivos)
    escribir("estado_minuto.csv", ["id_partida", "minuto", "dif_oro", "dif_xp", "dif_subditos", "dif_asesinatos"], estados)
    print(f"Muestra sintetica: {len(partidas)} partidas, {len(objetivos)} filas de objetivos, "
          f"{len(estados)} filas de estado_minuto en {SALIDA}")


if __name__ == "__main__":
    main()

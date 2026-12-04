# Datos y términos de Riot

## Qué es público y qué es privado

| Se queda privado (`data/private/`, fuera de git) | Se publica |
|---|---|
| Partidas y líneas de tiempo brutas (JSON de Riot) | Consultas SQL y script de extracción |
| `lol.duckdb` con ids secuenciales | Tablas agregadas (solo agregados, sin ids) |
| `mapa_ids.csv` (match_id → id_partida) | Muestra **sintética** con el mismo esquema |
| | Notebook y dashboard alimentados solo con agregados |

## Puntos de los términos

- https://developer.riotgames.com/terms: Riot es dueño de lo que devuelve la API; solo licencia mostrar la *Game Information* a los usuarios de una aplicación; no se puede "use, distribute or transmit the Game Information in any manner not authorized".
- https://developer.riotgames.com/policies/general: no desanonimizar jugadores, no apuestas, no rankings tipo MMR/ELO de jugadores; texto legal obligatorio.

## Qué hace este caso

| Punto | Medida |
|---|---|
| No redistribuir datos | Nada fila a fila real se publica; solo SQL, código, agregados y muestra sintética |
| No desanonimizar | Sin PUUID, Riot ID, nombres ni match_id; ids secuenciales; mapa solo en `data/private/` |
| Sin ranking de jugadores | El análisis es por partida y equipo, nunca por jugador |
| Texto legal | Incluido en README sección 11 |

## Lista antes de publicar

- [ ] `python src/verificar_privacidad.py .` sin fallos.
- [ ] Tableau Public recibe solo agregados (con `n` ≥ 10 por celda), nunca tablas fila a fila.
- [ ] Ningún id de Riot en código, notebooks ni imágenes.

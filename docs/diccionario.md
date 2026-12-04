# Diccionario de datos

Tablas del DuckDB privado (`data/private/lol.duckdb`); la muestra sintética (`data/sample/`) tiene el mismo esquema. La columna "observado" resume lo medido en las 181.722 partidas finales; se regenera con `src/extraer.py`.

## `partidas` — una fila por partida

| columna | tipo | descripción | campo de origen (Riot JSON) | observado | faltantes | notas |
|---|---|---|---|---|---|---|
| id_partida | entero | id secuencial tras barajar con semilla 42 | (no existe; lo creas) | 1 a 181.722, único | 0 | La correspondencia con el `matchId` de Riot está solo en `data/private/mapa_ids.csv`. |
| fecha | fecha | solo el día | info.gameStartTimestamp | 2024-11-15 a 2026-11-18; 550 días distintos | 0 | Día calendario del inicio de la partida (UTC). |
| parche | texto | versión del juego | info.gameVersion | 50 parches, de 14.22 a 16.9 (orden de texto); los 4 más jugados (16.19 a 16.22) tienen el 94 % de las partidas | 0 | Se guarda `mayor.menor` (p. ej. 16.21). Los parches con menos de 10 partidas se agrupan en las salidas publicadas. |
| duracion_s | entero | duración en segundos | info.gameDuration | 300 a 5.097; mediana 1.817 | 0 | Ya filtrado a 300 s o más (D2). |
| gana_azul | booleano | ¿ganó el lado azul? | info.teams[].win | 49,2 % verdadero (89.373 de 181.722) | 0 | Azul = teamId 100. El rojo gana el 50,8 %. |
| fuente | texto | `sintetico` en la muestra | (no existe) | `real` en todas las filas | 0 | La muestra sintética usa `sintetico`; los datos reales nunca salen de `data/private/`. |
| origen_timeline | texto | de qué muestra viene su línea de tiempo | (no existe) | `muestra_original` 2.820; `muestra_aleatoria` 9.091; vacío 169.811 | 169.811 (sin línea de tiempo) | La muestra aleatoria se sorteó con semilla 42 entre las partidas finales sin línea de tiempo (D16). Coincide exactamente con las partidas que tienen filas en `estado_minuto`. |

## `objetivos_equipo` — partida × lado × objetivo

2.907.435 filas: una por partida, lado y objetivo presente (`champion`, `tower`, `dragon`, `herald`, `baron`, `inhibitor`, `horde` en las 181.722 partidas; `voidGator` en 170.446; `atakhan` en 11.228).

| columna | tipo | descripción | campo de origen | observado | faltantes | notas |
|---|---|---|---|---|---|---|
| id_partida | entero | clave a `partidas` | — | 181.722 partidas distintas | 0 | La clave (id_partida, lado, objetivo) es única; se verifica al escribir. |
| lado | texto | azul / rojo | info.teams[].teamId | azul 1.453.719 filas; rojo 1.453.716 | 0 | 100 = azul, 200 = rojo. La diferencia de 3 filas son los objetivos presentes en un solo equipo. |
| objetivo | texto | champion, tower, dragon, herald, baron, inhibitor, horde | info.teams[].objectives.* | 9 valores: los 7 anteriores más atakhan y voidGator | 0 | atakhan/voidGator solo a veces. Mapeo: herald ← riftHerald; champion ← champion (primera sangre = objetivo='champion' AND primero). `voidGator` no tiene `primero` verdadero en ninguna partida. |
| primero | booleano | ¿obtuvo el primero? | objectives.*.first | verdadero en 1.185.863 filas de 2.907.435 | 0 | No hay partidas con dos equipos en `primero` verdadero para el mismo objetivo. Ver `objetivos_cobertura.csv` para partidas sin primero. |
| cantidad | entero | cuántos obtuvo | objectives.*.kills | 0 a 101 (champion: 0 a 101; tower 0 a 19; inhibitor 0 a 14; dragon 0 a 9; baron 0 a 5) | 0 | Para `champion` es el total de asesinatos del equipo (oficial). Atakhan 0 a 1, herald 0 a 1. |

## `estado_minuto` — partida × minuto (solo partidas con línea de tiempo)

364.585 filas de 11.911 partidas (2.820 de la muestra original y 9.091 de la aleatoria). Todas las columnas `dif_*` son azul menos rojo.

| columna | tipo | descripción | campo de origen | observado | faltantes | notas |
|---|---|---|---|---|---|---|
| id_partida | entero | clave a `partidas` | — | 11.911 partidas distintas | 0 | Todas están en el conjunto final. |
| minuto | entero | minuto de juego | frames[].timestamp | 0 a 59; cada partida llega hasta el último minuto entero, mínimo 5 | 0 | El minuto k es el frame de índice k solo si su marca cae a menos de 1 s de k·60.000 ms; el frame final parcial se descarta (D4). |
| dif_oro | entero | diferencia de oro | participantFrames.totalGold | −21.132 a 21.511; 15.525 filas exactamente en 0 (11.911 en el minuto 0) | 0 | Suma de los cinco jugadores azules menos los cinco rojos. |
| dif_xp | entero | diferencia de experiencia | participantFrames.xp | −37.729 a 34.154 | 0 | Misma regla de signo. |
| dif_subditos | entero | diferencia de súbditos | minionsKilled + jungleMinionsKilled | −336 a 331 | 0 | Súbditos de línea más monstruos de la jungla. |
| dif_asesinatos | entero | diferencia de asesinatos | events[] (tipo de asesinato) | −42 a 47 | 0 | Acumulado, atribuido por la víctima (D5). Cuadra con el total oficial en 11.637 de 11.911 partidas; en 274 difiere. |

Participantes 1–5 son azul y 6–10 rojo (confirmado con `participants[].teamId` al leer cada partida).

## `senales_tempranas` — una fila por partida (181.722)

Señales del bloque `info.participants[].challenges` del match-v5, presentes en todas las partidas. Cada `dif_*` es la suma de los cinco jugadores azules menos la de los cinco rojos; queda vacía si falta el dato en algún jugador o si la partida es más corta que la ventana de la señal (no se rellena con 0). Las columnas `n_*` (0 a 10) cuentan cuántos jugadores tenían el dato; se usan solo como control.

| columna | tipo | campo de origen (`challenges`) | observado | faltantes | notas |
|---|---|---|---|---|---|
| dif_takedowns15 | entero | takedownsFirstXMinutes | −62 a 68 | 2.966 (duración < 900 s) | Asesinatos más asistencias hasta el minuto 15. |
| dif_cs10 | entero | laneMinionsFirst10Minutes | −138 a 157 | 1.521 (duración < 600 s) | Súbditos de línea al minuto 10. |
| dif_jungla10 | entero | jungleCsBefore10Minutes | −90 a 92 | 1.521 (duración < 600 s) | Monstruos de la jungla al minuto 10. |
| dif_oro_exp_linea | entero | laningPhaseGoldExpAdvantage | −5 a 5 | 3.621 | Indicador por jugador de ventaja de oro y experiencia en la fase de línea. Riot no documenta el minuto exacto; se asume cercano al 15. |
| dif_oro_exp_temprano | entero | earlyLaningPhaseGoldExpAdvantage | −5 a 5 | 2.070 | Igual, en la fase temprana. |
| dif_takedown_primera_torre | entero | takedownOnFirstTurret | −5 a 5 | 0 | Jugadores que participaron en la primera torre. |
| primera_torre | 0/1 | firstTurretKilled | 1 = azul, 0 = rojo | 2.338 | Difiere de `objetivos_equipo.tower.first` en 1.743 de 179.384 partidas (~1 %). |
| primera_sangre | 0/1 | firstBloodKill (campo del participante, no de `challenges`) | 1 = azul, 0 = rojo | 751 | Cuadra con `champion.first` en todas las partidas comparables (180.971). |

## `senales_control` — una fila por partida (181.722)

Campos de `challenges` que parecen tempranos pero se calculan sobre toda la partida (`dif_placas_torre`, `dif_oro_por_min`, `dif_torres_takedown`, `dif_solo_kills`, `dif_scuttle`, `dif_max_ventaja_cs`, `dif_max_ventaja_nivel`, `dif_quick_first_turret`, `dif_aces15`). Solo sirven para mostrar la fuga: con ellos el AUC sube a 0,97–0,997 (`senales_fuga.csv`). No entran en ningún modelo.

## `senales_puntaje` y `senales_modelo` — salida de `src/senales.py`

- `senales_puntaje`: partida × modelo (3 × 176.978 filas). Probabilidad predicha fuera de muestra (5 particiones por `id_partida % 5`) de tres modelos logísticos sobre la población común (duración ≥ 900 s y las 8 señales con dato): `conjunto_8`, `sin_torre_sangre` y `solo_cs_jungla`.
- `senales_modelo`: modelo × variable. Coeficiente estandarizado, media, desviación y n del ajuste con todas las partidas de la población común.

## Aviso de grano

`objetivos_equipo` es partida × lado × objetivo y `estado_minuto` es partida × minuto; `senales_tempranas` y `senales_control` son una fila por partida y se unen 1 a 1. Unirlas directamente por `id_partida` multiplica filas; agrega una de las dos al grano de partida antes de unir. Todas las consultas de `sql/` lo hacen así y declaran su grano en la cabecera.

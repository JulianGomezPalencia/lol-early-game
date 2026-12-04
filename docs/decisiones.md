# Decisiones de preparación

Todas las cifras de este documento salen de `src/extraer.py` (tablas `exclusiones`, `conciliacion` y `verificaciones` del DuckDB privado) y de `src/analisis.py` (carpeta `data/derived/`). Se regeneran con `python src/extraer.py` y `python src/analisis.py`; los intervalos por bloques, con `python src/intervalos.py`.

## Tabla de decisiones

| id | regla | motivo | partidas afectadas | alternativa descartada |
|---|---|---|---|---|
| D1 | Solo cola 420 (Solo/Duo clasificatoria). | Es la población del caso; otras colas tienen otras reglas de juego. | 1 excluida (cola distinta de 420) | Incluir todas las colas y filtrar al analizar. |
| D2 | Solo partidas de 300 s o más. | Una partida de menos de 5 minutos (remake o abandono) no tiene ventaja de minuto 5 en adelante que medir. | 8.709 excluidas | Mantenerlas y dejar que caigan por no tener frame; habría inflado el denominador de las tasas por lado. |
| D3 | `id_partida` es un entero secuencial tras barajar los archivos con semilla 42. La tabla de correspondencia con el `matchId` de Riot queda solo en `data/private/mapa_ids.csv`. | Ninguna tabla publicable debe permitir volver al `matchId`; la semilla fija hace repetible la numeración. | 181.722 | Numerar por fecha: filtraría el orden temporal en el id. |
| D4 | Minuto *k* = frame de índice *k* de la línea de tiempo, solo si su marca de tiempo está a menos de 1 s de *k*·60.000 ms. El último frame (parcial, cae en la duración de la partida) se descarta. | El último frame no es un minuto exacto; contarlo como minuto 10 o 15 mezcla una foto de otro momento. | 11.712 frames parciales descartados; 13 líneas de tiempo cuyo frame parcial cae en el índice 10 y 22 en el 15 (en la muestra original eran 1 y 4) | Redondear el frame parcial al minuto más cercano (es lo que hacían las tablas previas, ver D13). |
| D5 | Los asesinatos de la línea de tiempo se atribuyen por la **víctima** (muere un jugador del equipo A, suma al equipo B). | Atribuir por `killerId` no cuadra con el total oficial `champion.kills` en 440 de 2.820 partidas (cuadra en 2.380); por víctima cuadra en 2.771 de 2.820. Las ejecuciones por torre o súbdito no traen `killerId` de jugador (540 de 175.099 eventos) y por víctima quedan bien atribuidas. | 11.911 líneas de tiempo; 274 siguen sin cuadrar (en la muestra original eran 49: 47 con 1 asesinato más y 2 con 2 más) | Atribuir por `killerId` y excluir las ejecuciones. |
| D6 | Los empates exactos de oro (`dif_oro = 0`) no entran en las tasas del equipo líder. | No hay "líder" en un empate; se cuentan aparte. Hay 3 empates en el minuto 10 y 1 en el 15. | 15.525 filas partida × minuto de 364.585 (11.911 son el minuto 0, donde todo empata) | Asignar el empate al azul. |
| D7 | Primer objetivo: la tasa es victorias del equipo que lo obtuvo primero / partidas con exactamente un `first = true`. | Si ningún equipo tiene `first`, o los dos, el objetivo no está definido en esa partida. En los datos hay 0 casos contradictorios. | Ver `data/derived/objetivos_cobertura.csv` | Contar partidas sin primero como "no". |
| D8 | `atakhan` y `voidGator` se guardan solo cuando aparecen en la partida; no se rellenan con ceros. | Un 0 inventado tiraría hacia abajo la tasa de los parches donde el objetivo no existe. `atakhan` existe en 11.228 partidas; `voidGator` está en 170.446 pero no tiene `first = true` en ninguna. | 21 partidas con un objetivo presente en un solo equipo se conservan (las tablas previas las trataban como ausentes) | Rellenar con ceros. |
| D9 | Toda tasa lleva intervalo de Wilson del 95 % y su `n`. No se publica ninguna celda con `n` < 10; los parches con menos de 10 partidas se agrupan como "otros (< 10 partidas)". | Evita celdas inestables y reduce el riesgo de reidentificación. | `verificar_privacidad.py` lo comprueba | Mostrar intervalos normales (Wald); fallan cerca de 0 y 1. |
| D10 | Remontada = gana el equipo que iba abajo en oro en el minuto *m*. Se mide por minuto y por tramo de desventaja. | Es una definición medible con el dato; no dice nada sobre cómo cambió la partida entre *m* y el final. | 11.911 partidas con línea de tiempo (vivas en *m*) | Definir remontada con la desventaja máxima durante la partida. |
| D11 | Oro y remontadas usan las 11.911 partidas con línea de tiempo (2024-12-24 a 2026-11-18, 40 parches); objetivos y señales tempranas usan las 181.722 partidas (2024-11-15 a 2026-11-18, 50 parches; 97,6 % en 16.16–16.22). Las dos muestras de línea de tiempo (original y aleatoria) se juntan sin ponderar. | La muestra aleatoria da el mismo AUC del oro al minuto 15 que la original (diferencia +0,003, IC −0,023 a 0,029), así que juntarlas no cambia el resultado y cuadruplica el n. | — | Usar solo la muestra aleatoria (pierde 2.820 partidas sin ganar nada) o reponderar (no hay base para los pesos). |
| D12 | La calibración al minuto 15 se toma de la tabla de un modelo previo del autor (412 partidas de su prueba), no se reentrena. | El caso responde si se puede confiar en un "70 %", no construye un modelo nuevo. | 412 (bins de 30 a 61) | Reentrenar un modelo propio. |
| D13 | El control contra las tablas agregadas previas del autor se hace con un corte por fecha de archivo (`--corte-mtime`) que reproduce su población y con el conjunto completo actual. | Esas tablas se calcularon antes de que llegaran 1.440 partidas más y las 9.093 líneas de tiempo aleatorias. | Ver sección "Conciliación con las tablas previas" | Forzar que el número coincida. |
| D14 | Muestra aleatoria de líneas de tiempo: se sortean con semilla 42 hasta 20.000 partidas finales sin línea de tiempo y se descargan en ese orden (`src/descargar_timelines.py`). La descarga se detuvo en 9.093 (el Mac se suspendía con batería). | Cualquier prefijo de un sorteo aleatorio fijo sigue siendo una muestra aleatoria; no hace falta completar las 20.000 para que sea representativa. | 9.093 archivos; 2 incompletos (E6), 9.091 usadas | Elegir partidas recientes o por jugador: repetiría el sesgo de la muestra original. |
| D15 | Señales tempranas del resumen (`challenges`), azul − rojo, solo si los 10 jugadores traen el dato y la partida dura al menos la ventana de la señal (600 s o 900 s); si no, NULL. Los campos que se calculan sobre toda la partida (placas, oro por minuto, torres, nivel máximo) quedan en `senales_control` y no entran en el modelo. | Una señal truncada o calculada sobre toda la partida mezcla información del final y infla el AUC (0,97–0,997 con los campos de fuga). | 2.966 partidas sin señales de 15 min; población común de las 8 señales: 176.978 | Rellenar con 0 o usar los campos de fuga. |
| D16 | `partidas.origen_timeline` marca la muestra de cada línea de tiempo (`muestra_original`, `muestra_aleatoria` o vacío). | Permite comparar las dos muestras y verificar la representatividad. | 2.820 / 9.091 / 169.811 | Una carpeta por muestra sin marca en la tabla. |
| D17 | Intervalos con bootstrap por bloques (`src/intervalos.py`, B = 2.000, semilla 42) por día, semana y jugador ancla. Se reporta el más ancho entre el iid y los esquemas con 30 bloques o más. | Las partidas comparten jugadores y días, así que tratarlas como independientes subestima la incertidumbre: los bloques de día o semana ensanchan cerca de un 10 % en la mediana, hasta 40 % en 9 de cada 10 estimaciones y 57 % como máximo; los de jugador, 1 % en la mediana y 12 % como máximo. La población del modelo conjunto es la misma que en `sql/07_senales.sql` (176.978 partidas: primera torre y primera sangre vacías si nadie o los dos equipos la tienen). | Señales tempranas y KPI | Reportar solo Wilson iid. |

## Exclusiones

| id | criterio de exclusión | partidas | ¿se reporta aparte? |
|---|---|---|---|
| E1 | Archivo de partida ilegible | 0 | Sí, `exclusiones` en el DuckDB |
| E2 | `matchId` duplicado | 0 | Sí |
| E3 | Cola distinta de 420 | 1 | Sí |
| E4 | Duración < 300 s | 8.709 | Sí |
| E5 | Estructura incompleta (sin dos equipos 100/200, un solo ganador, `first` booleano o participantes 1–5/6–10) | 0 | Sí |
| E6 | Línea de tiempo ilegible o con `participantFrames` incompletos | 2 (muestra aleatoria; 0 en la original) | Sí |
| E7 | Línea de tiempo duplicada | 0 | Sí |
| E8 | Línea de tiempo cuya partida no está en el conjunto final | 0 | Sí |
| E9 | Frame parcial (no cae en minuto entero) | 11.712 frames (no partidas) | Sí |
| E10 | Señales de 15 min con partida de menos de 900 s; de 10 min con menos de 600 s | 2.966 y 1.521 (señal vacía, la partida se conserva) | Sí |

## Conciliación

| paso | partidas | dif. con el paso anterior | nota |
|---|---|---|---|
| Archivos encontrados | 190.432 | — | Archivos `.json.gz` de partida en el directorio de origen. |
| Leídos | 190.432 | 0 | Ninguno ilegible. |
| Sin duplicados | 190.432 | 0 | Un `matchId` por archivo. |
| Cola válida (420) | 190.431 | −1 | Una partida de otra cola. |
| Duración ≥ 300 s | 181.722 | −8.709 | Remakes y abandonos tempranos. |
| Estructura válida (final) | 181.722 | 0 | Todas tienen dos equipos, un ganador y participantes 1–10. |
| Con línea de tiempo | 11.911 | — | 11.913 archivos encontrados (2.820 de la muestra original y 9.093 de la aleatoria); 2 aleatorios incompletos; 11.911 leídos y ligados a una partida del conjunto final (2.820 + 9.091). |

Control del grano al escribir: `partidas` 181.722 filas (una por partida); `objetivos_equipo` 2.907.435 (partida × lado × objetivo, único); `estado_minuto` 364.585 (partida × minuto, único; mínimo 0 y máximo 59); `senales_tempranas` y `senales_control` 181.722 (una por partida).

## Verificaciones contra los datos

| verificación | evaluadas | discrepancias | qué se hizo |
|---|---|---|---|
| Asesinatos de la línea de tiempo = `champion.kills` oficial | 11.911 | 274 | Se atribuye por víctima (D5). Se declaran en README. |
| Eventos de asesinato sin `killerId` de jugador (ejecuciones) | 775.998 | 2.336 | Se atribuyen por víctima; ya no son exclusión. |
| Frame parcial en el índice 10 | 11.911 | 13 | Se descarta (D4). |
| Frame parcial en el índice 15 | 11.911 | 22 | Se descarta (D4). |
| Objetivo presente en un solo equipo | 181.722 | 21 | Se conserva sin rellenar (D8). |
| Partidas finales sin parche reconocible | 181.722 | 0 | — |
| `primera_torre` de las señales = `tower.first` oficial | 179.384 | 1.743 | Se usa el campo de `challenges` y se declara (~1 %). |
| `primera_sangre` de las señales = `champion.first` oficial | 180.971 | 0 | — |
| `origen_timeline` = partidas con filas en `estado_minuto` | 11.911 | 0 | — |

## Conciliación con las tablas previas

El control compara 74 celdas (remontadas por minuto y tramo, y objetivos por lado) con las tablas agregadas previas del autor, calculadas sobre la primera recolección. Se hicieron dos corridas: una con el corte `--corte-mtime 2026-11-16 18:57:16`, que reproduce la población de esas tablas (188.917 partidas en el corte, 180.282 tras filtros), y una con el conjunto completo actual. Salida celda a celda: `data/derived/conciliacion_original.csv`. El `n_referencia` de las tablas previas es 180.282, igual a las partidas finales de la corrida con corte.

| tabla previa | cifra previa | cifra mía | diferencia | explicación |
|---|---|---|---|---|
| Totales de objetivos tempranos (first kill, torre, dragón, heraldo) en el corte | 180.130 / 177.993 / 179.245 / 162.720 | iguales | 0 | Con el mismo corte los totales coinciden exactamente. |
| Totales de esos objetivos en el conjunto completo | igual que arriba | 181.568 / 179.411 / 180.675 / 164.015 | +0,80 % | Hay 1.440 partidas más que en las tablas previas (llegaron después de su corte). |
| `remontadas`, minuto 10, tramo 2.000–3.000 | n 512; líder gana 391 | n 511; líder gana 390 | −1 | Una línea de tiempo cuyo frame parcial cae en el índice 10; las tablas previas lo contaban como minuto 10, aquí se descarta (D4). |
| `remontadas`, minuto 15, tramo 3.000–5.000 | n 650; líder gana 528 | n 649; líder gana 527 | −1 | Frame parcial en el índice 15 (D4). |
| `remontadas`, minuto 15, tramo 5.000+ | n 550; líder gana 517 | n 547; líder gana 514 | −3 | Tres líneas de tiempo con frame parcial en el índice 15 (D4). Total en las dos celdas: 4 = lo esperado por la verificación. |
| `objetivos`, atakhan, total | n 507; gana 398 | n 528; gana 417 (corte) | +21 / +19 | 21 partidas tienen atakhan en un solo equipo; las tablas previas las trataban como ausentes, aquí se conservan (D8). Coincide con la verificación (21). |
| `objetivos`, atakhan, azul / rojo | n 255 / 252 | n 267 / 261 (corte) | +12 / +9 | Mismas 21 partidas, repartidas por el lado que sí lo tiene. |
| Resto de celdas de `objetivos` | — | — | 0 en el corte | Sin diferencias. |
| Conjunto completo, `remontadas` | n total 5.578 | +17.950 | +321,8 % | Entraron las 9.091 líneas de tiempo aleatorias; sobre las 2.820 originales la diferencia sigue siendo −5 (frame parcial). |
| Conjunto completo, `objetivos` | n total 2.352.964 | +18.762 | +0,80 % | Las 1.440 partidas añadidas (+0,80 %) más las 21 de atakhan. |

Resultado: en el corte hay 12 celdas distintas de 74, y las 12 están explicadas por dos causas verificadas en los datos (frame parcial y objetivo en un solo equipo). Las diferencias del conjunto completo son esas mismas más las partidas nuevas. En el conjunto completo, el aumento de atakhan es 28 (535 − 507): 21 por la regla D8 y 7 por las partidas añadidas; esos 7 son el resto, no se aislaron por separado.

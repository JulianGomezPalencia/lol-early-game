-- Propósito: Pregunta 2. ¿Con qué frecuencia el equipo que va abajo en oro termina ganando, minuto a minuto?
-- Población: partidas con línea de tiempo vivas en el minuto m (m = 5 a 30), sin empate en oro.
-- Denominador: partidas de esa población (todas las desventajas) y, aparte, las que tienen desventaja >= 3.000 de oro.
-- Entrada(s) y grano: lider_oro (partida x minuto, vista creada en 03_oro.sql).
-- Grano de salida: una fila por minuto. Columnas con base < 10 quedan en NULL.
-- Control / conciliación esperada: remontadas = n - victorias_lider de 03_oro (oro_lider_por_minuto); en el agregado del minuto 15, 11.720 - 8.459 = 3.261.
-- salida: remontadas_por_minuto.csv
SELECT minuto,
       COUNT(*) AS n,
       SUM((NOT gana_lider)::INT) AS remontadas,
       round(AVG((NOT gana_lider)::INT), 4) AS tasa_remontada,
       wilson_bajo(SUM((NOT gana_lider)::INT), COUNT(*)) AS wilson_bajo,
       wilson_alto(SUM((NOT gana_lider)::INT), COUNT(*)) AS wilson_alto,
       CASE WHEN COUNT(*) FILTER (WHERE ventaja >= 3000) >= 10 THEN COUNT(*) FILTER (WHERE ventaja >= 3000) END AS n_desde_3000,
       CASE WHEN COUNT(*) FILTER (WHERE ventaja >= 3000) >= 10
            THEN SUM((NOT gana_lider)::INT) FILTER (WHERE ventaja >= 3000) END AS remontadas_desde_3000,
       CASE WHEN COUNT(*) FILTER (WHERE ventaja >= 3000) >= 10
            THEN round(AVG((NOT gana_lider)::INT) FILTER (WHERE ventaja >= 3000), 4) END AS tasa_desde_3000
FROM lider_oro
WHERE minuto BETWEEN 5 AND 30
GROUP BY minuto
HAVING COUNT(*) >= 10
ORDER BY minuto;

-- Propósito: Pregunta 2. ¿Hasta qué tamaño de desventaja se ven remontadas? Tasa de remontada por tramo de desventaja.
-- Población: partidas con línea de tiempo vivas en el minuto m (m = 10, 15, 20, 25, 30), sin empate en oro.
-- Denominador: partidas de esa población y tramo. En el minuto 10 la cola se corta en 5.000 (solo hay 54 partidas); desde el minuto 15 se parte en 5.000-7.500, 7.500-10.000 y 10.000+.
-- Entrada(s) y grano: lider_oro (partida x minuto).
-- Grano de salida: minuto x tramo de desventaja. Celdas con n < 10 omitidas.
-- Control / conciliación esperada: n y remontadas de los tramos 0-5.000 coinciden con 03_oro; la suma de las colas desde 5.000 coincide con el tramo 5.000+ de 03_oro.
-- salida: remontadas_por_deficit.csv
WITH t AS (
  SELECT minuto, ventaja, gana_lider,
         CASE WHEN ventaja < 1000 THEN 0 WHEN ventaja < 2000 THEN 1000 WHEN ventaja < 3000 THEN 2000
              WHEN ventaja < 5000 THEN 3000
              WHEN minuto = 10 THEN 5000
              WHEN ventaja < 7500 THEN 5000 WHEN ventaja < 10000 THEN 7500 ELSE 10000 END AS desde,
         CASE WHEN ventaja < 1000 THEN 1000 WHEN ventaja < 2000 THEN 2000 WHEN ventaja < 3000 THEN 3000
              WHEN ventaja < 5000 THEN 5000
              WHEN minuto = 10 THEN NULL
              WHEN ventaja < 7500 THEN 7500 WHEN ventaja < 10000 THEN 10000 ELSE NULL END AS hasta
  FROM lider_oro WHERE minuto IN (10, 15, 20, 25, 30)
)
SELECT minuto, desde AS desventaja_desde, hasta AS desventaja_hasta,
       COUNT(*) AS n, SUM((NOT gana_lider)::INT) AS remontadas,
       round(AVG((NOT gana_lider)::INT), 4) AS tasa_remontada,
       wilson_bajo(SUM((NOT gana_lider)::INT), COUNT(*)) AS wilson_bajo,
       wilson_alto(SUM((NOT gana_lider)::INT), COUNT(*)) AS wilson_alto
FROM t
GROUP BY ALL
HAVING COUNT(*) >= 10
ORDER BY minuto, desde;

-- Propósito: Pregunta 2. Mayor desventaja de oro con la que un equipo ganó, por minuto (un máximo, no una fila de partida).
-- Población: partidas con línea de tiempo vivas en el minuto m (m = 10, 15, 20, 25, 30), sin empate en oro.
-- Denominador: no es tasa; es el máximo sobre las partidas ganadas por el equipo que iba abajo.
-- Entrada(s) y grano: lider_oro (partida x minuto).
-- Grano de salida: una fila por minuto (se publica solo si hay al menos 10 remontadas en ese minuto).
-- Control / conciliación esperada: cada máximo >= el límite inferior del último tramo con remontadas en remontadas_por_deficit.
-- salida: remontadas_maxima_desventaja.csv
SELECT minuto, COUNT(*) FILTER (WHERE NOT gana_lider) AS n, max(ventaja) FILTER (WHERE NOT gana_lider) AS max_desventaja_con_victoria
FROM lider_oro
WHERE minuto IN (10, 15, 20, 25, 30)
GROUP BY minuto
HAVING COUNT(*) FILTER (WHERE NOT gana_lider) >= 10
ORDER BY minuto;

-- Propósito: control de empates en oro (excluidos de las tasas de arriba).
-- Población: partidas con línea de tiempo vivas en el minuto m (m = 10, 15).
-- Denominador: todas las partidas con frame en el minuto m.
-- Entrada(s) y grano: estado_minuto (partida x minuto).
-- Grano de salida: una fila por minuto.
-- Control / conciliación esperada: empates = 2 en el minuto 10 y 1 en el minuto 15 (igual que en las tablas previas).
SELECT minuto, COUNT(*) AS con_frame, COUNT(*) FILTER (WHERE dif_oro = 0) AS empates,
       COUNT(*) FILTER (WHERE dif_oro <> 0) AS con_lider
FROM estado_minuto WHERE minuto IN (10, 15) GROUP BY minuto ORDER BY minuto;

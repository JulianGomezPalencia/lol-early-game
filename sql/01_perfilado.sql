-- Propósito: perfilar lo que se cargó: tamaño de cada tabla, rango de fechas y cobertura de la línea de tiempo.
-- Población: todas las partidas válidas (cola 420, >= 300 s) y las que tienen línea de tiempo.
-- Denominador: partidas finales (N) para el perfil global y partidas vivas en el minuto m para la cobertura.
-- Entrada(s) y grano: partidas (1 fila por partida), estado_minuto (partida x minuto).
-- Grano de salida: una fila por métrica.
-- Control / conciliación esperada: partidas = 181.722 (o 180.282 con el corte de mtime), líneas de tiempo = 11.911 (2.820 originales + 9.091 aleatorias).
SELECT 'partidas' AS metrica, COUNT(*) AS valor FROM partidas
UNION ALL SELECT 'partidas con línea de tiempo', COUNT(DISTINCT id_partida) FROM estado_minuto
UNION ALL SELECT 'filas objetivos_equipo', COUNT(*) FROM objetivos_equipo
UNION ALL SELECT 'filas estado_minuto', COUNT(*) FROM estado_minuto
UNION ALL SELECT 'parches distintos', COUNT(DISTINCT parche) FROM partidas
UNION ALL SELECT 'duración mediana (s)', median(duracion_s)::BIGINT FROM partidas
UNION ALL SELECT 'victorias del lado azul (%)', round(100.0 * AVG(gana_azul::INT), 2)::DOUBLE FROM partidas;

-- Propósito: periodo y poblaciones de cada pregunta (fecha mínima y máxima).
-- Población: todas las partidas / partidas con línea de tiempo (dos poblaciones distintas).
-- Denominador: partidas de cada población.
-- Entrada(s) y grano: partidas (1 fila por partida), estado_minuto agregada a partida (EXISTS: no multiplica filas).
-- Grano de salida: una fila por población.
-- Control / conciliación esperada: todas = 181.722; con línea de tiempo = 11.911 (2024-12-24 a 2026-11-18).
-- salida: poblaciones.csv
SELECT 'todas las partidas' AS poblacion, COUNT(*) AS n, MIN(fecha) AS desde, MAX(fecha) AS hasta,
       COUNT(DISTINCT parche) AS parches
FROM partidas
UNION ALL
SELECT 'partidas con línea de tiempo', COUNT(*), MIN(fecha), MAX(fecha), COUNT(DISTINCT parche)
FROM partidas p
WHERE EXISTS (SELECT 1 FROM estado_minuto e WHERE e.id_partida = p.id_partida);

-- Propósito: partidas por mes (sesgo temporal de la muestra).
-- Población: todas las partidas válidas.
-- Denominador: no es tasa; n = partidas del mes.
-- Entrada(s) y grano: partidas (1 fila por partida).
-- Grano de salida: una fila por mes.
-- Control / conciliación esperada: la suma de n = total de partidas.
-- salida: partidas_por_mes.csv
SELECT strftime(fecha, '%Y-%m') AS mes, COUNT(*) AS n
FROM partidas
GROUP BY 1
HAVING COUNT(*) >= 10
ORDER BY 1;

-- Propósito: partidas por parche; los parches con menos de 10 partidas se agrupan para no publicar celdas pequeñas.
-- Población: todas las partidas válidas.
-- Denominador: no es tasa; n = partidas del parche.
-- Entrada(s) y grano: partidas (1 fila por partida).
-- Grano de salida: una fila por parche (más una fila 'otros (< 10 partidas)').
-- Control / conciliación esperada: la suma de n = total de partidas.
-- salida: partidas_por_parche.csv
WITH conteo AS (
  SELECT parche, COUNT(*) AS n,
         TRY_CAST(split_part(parche, '.', 1) AS INT) * 1000 + TRY_CAST(split_part(parche, '.', 2) AS INT) AS orden
  FROM partidas GROUP BY parche
)
SELECT parche, n FROM (
  SELECT parche, n, orden FROM conteo WHERE n >= 10
  UNION ALL
  SELECT 'otros (< 10 partidas)', SUM(n), 999999 FROM conteo WHERE n < 10 HAVING SUM(n) >= 10
) ORDER BY orden;

-- Propósito: cobertura de la línea de tiempo por minuto (cuántas partidas siguen vivas en el minuto m).
-- Población: partidas con línea de tiempo.
-- Denominador: no es tasa; n = partidas con frame en el minuto m. Cae con m porque las partidas terminan.
-- Entrada(s) y grano: estado_minuto (partida x minuto).
-- Grano de salida: una fila por minuto.
-- Control / conciliación esperada: minuto 0 = 11.911 (todas las líneas de tiempo).
-- salida: cobertura_minuto.csv
SELECT minuto, COUNT(*) AS n
FROM estado_minuto
GROUP BY minuto
HAVING COUNT(*) >= 10
ORDER BY minuto;

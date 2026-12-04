-- Propósito: vista auxiliar: una fila por partida y objetivo con cuántos 'primero' hay (0, 1 o 2) y qué lado lo logró.
-- Población: todas las partidas válidas.
-- Denominador: partidas que tienen ese objetivo en objetivos_equipo (atakhan y voidGator solo existen en algunas).
-- Entrada(s) y grano: objetivos_equipo (partida x lado x objetivo) agregada a partida x objetivo antes de unir con partidas.
-- Grano de salida: partida x objetivo (agregar antes de unir evita multiplicar filas; 2 filas de lado -> 1).
-- Control / conciliación esperada: filas = partidas con el objetivo; cada partida tiene 0 o 1 'primero' por objetivo (2 = contradictorio).
CREATE OR REPLACE TEMP VIEW primero_objetivo AS
SELECT o.id_partida, o.objetivo,
       SUM(o.primero::INT) AS n_primeros,
       MAX(CASE WHEN o.primero THEN o.lado END) AS lado_primero,
       p.gana_azul, p.fecha
FROM objetivos_equipo o
JOIN partidas p ON p.id_partida = o.id_partida
GROUP BY o.id_partida, o.objetivo, p.gana_azul, p.fecha;

-- Propósito: Pregunta 3. Tasa de victoria del equipo que logra el primer objetivo, total y según el lado que lo logra.
-- Población: todas las partidas válidas con exactamente un 'primero' en ese objetivo.
-- Denominador: partidas con exactamente un equipo con first = true (las demás se cuentan en objetivos_cobertura). Por lado: condicionado a que ese lado logró el primero.
-- Entrada(s) y grano: primero_objetivo (partida x objetivo).
-- Grano de salida: objetivo x lado (total, azul, rojo). Celdas con n < 10 omitidas.
-- Control / conciliación esperada: con el corte de mtime coincide con objetivos.csv de las tablas previas (n y victorias de total, azul y rojo).
-- salida: objetivos_primero.csv
SELECT objetivo, COALESCE(lado_primero, 'total') AS lado,
       COUNT(*) AS n,
       SUM((lado_primero_x = gana_azul_x)::INT) AS victorias,
       round(AVG((lado_primero_x = gana_azul_x)::INT), 4) AS tasa_victoria,
       wilson_bajo(SUM((lado_primero_x = gana_azul_x)::INT), COUNT(*)) AS wilson_bajo,
       wilson_alto(SUM((lado_primero_x = gana_azul_x)::INT), COUNT(*)) AS wilson_alto
FROM (SELECT objetivo, lado_primero AS lado_primero, (lado_primero = 'azul') AS lado_primero_x, gana_azul AS gana_azul_x
      FROM primero_objetivo WHERE n_primeros = 1) s
GROUP BY GROUPING SETS ((objetivo), (objetivo, lado_primero))
HAVING COUNT(*) >= 10
ORDER BY objetivo, CASE COALESCE(lado_primero, 'total') WHEN 'total' THEN 0 WHEN 'azul' THEN 1 ELSE 2 END;

-- Propósito: cobertura de cada objetivo: cuántas partidas lo tienen, cuántas sin primero y cuántas contradictorias.
-- Población: todas las partidas válidas.
-- Denominador: partidas con ese objetivo en objetivos_equipo.
-- Entrada(s) y grano: primero_objetivo (partida x objetivo).
-- Grano de salida: una fila por objetivo.
-- Control / conciliación esperada: sin_primero de champion = 154, tower = 2.311, dragon = 1.047, herald = 17.707 (población actual); contradictorias = 0.
-- salida: objetivos_cobertura.csv
SELECT objetivo, COUNT(*) AS partidas,
       COUNT(*) FILTER (WHERE n_primeros = 1) AS con_primero,
       COUNT(*) FILTER (WHERE n_primeros = 0) AS sin_primero,
       COUNT(*) FILTER (WHERE n_primeros > 1) AS contradictorias
FROM primero_objetivo
GROUP BY objetivo
ORDER BY objetivo;

-- Propósito: referencia para leer la Pregunta 3: tasa de victoria de cada lado sin condicionar a ningún objetivo.
-- Población: todas las partidas válidas.
-- Denominador: todas las partidas válidas.
-- Entrada(s) y grano: partidas (1 fila por partida).
-- Grano de salida: una fila por lado.
-- Control / conciliación esperada: azul + rojo = total de partidas.
-- salida: lado_base.csv
SELECT 'azul' AS lado, COUNT(*) AS n, SUM(gana_azul::INT) AS victorias,
       round(AVG(gana_azul::INT), 4) AS tasa_victoria,
       wilson_bajo(SUM(gana_azul::INT), COUNT(*)) AS wilson_bajo,
       wilson_alto(SUM(gana_azul::INT), COUNT(*)) AS wilson_alto
FROM partidas
UNION ALL
SELECT 'rojo', COUNT(*), SUM((NOT gana_azul)::INT), round(AVG((NOT gana_azul)::INT), 4),
       wilson_bajo(SUM((NOT gana_azul)::INT), COUNT(*)), wilson_alto(SUM((NOT gana_azul)::INT), COUNT(*))
FROM partidas;

-- Propósito: Pregunta 3. ¿Importa más lograr varios primeros? Victorias del lado azul según cuántos de los 4 primeros tempranos logró.
-- Población: partidas válidas en que primera sangre, torre, dragón y heraldo tienen cada uno exactamente un primero (los cuatro definidos): 163.835 partidas de 181.722; faltan sobre todo las 17.707 sin heraldo. Con las 181.722 las tasas serían 17,8 / 32,3 / 51,2 / 68,9 / 80,5 %.
-- Denominador: esas partidas (una fila por partida; solo se mira el lado azul para no contar dos veces la misma partida).
-- Entrada(s) y grano: primero_objetivo (partida x objetivo), pivotada a partida (una fila por partida) antes de agrupar.
-- Grano de salida: una fila por número de primeros del lado azul (0 a 4). Celdas con n < 10 omitidas.
-- Control / conciliación esperada: la suma de n = partidas con los cuatro primeros definidos (<= total de partidas).
-- salida: objetivos_acumulados.csv
WITH por_partida AS (
  SELECT id_partida, gana_azul,
         COUNT(*) FILTER (WHERE n_primeros = 1) AS definidos,
         COUNT(*) FILTER (WHERE n_primeros = 1 AND lado_primero = 'azul') AS primeros_azul
  FROM primero_objetivo
  WHERE objetivo IN ('champion', 'tower', 'dragon', 'herald')
  GROUP BY id_partida, gana_azul
)
SELECT primeros_azul AS primeros_del_azul, COUNT(*) AS n, SUM(gana_azul::INT) AS victorias_azul,
       round(AVG(gana_azul::INT), 4) AS tasa_victoria_azul,
       wilson_bajo(SUM(gana_azul::INT), COUNT(*)) AS wilson_bajo,
       wilson_alto(SUM(gana_azul::INT), COUNT(*)) AS wilson_alto
FROM por_partida
WHERE definidos = 4
GROUP BY primeros_azul
HAVING COUNT(*) >= 10
ORDER BY primeros_azul;

-- Propósito: Pregunta 3, estabilidad en el tiempo: tasa de victoria del que logra el primero, por trimestre.
-- Población: todas las partidas válidas con exactamente un 'primero' (primera sangre, torre, dragón, heraldo). Muy sesgada a 2026-Q3 y Q4.
-- Denominador: partidas del trimestre con exactamente un primero en ese objetivo.
-- Entrada(s) y grano: primero_objetivo (partida x objetivo).
-- Grano de salida: objetivo x trimestre. Celdas con n < 10 omitidas.
-- Control / conciliación esperada: la suma de n por objetivo = n 'total' de objetivos_primero.
-- salida: objetivos_por_trimestre.csv
SELECT objetivo, strftime(fecha, '%Y') || '-T' || quarter(fecha) AS trimestre,
       COUNT(*) AS n, SUM((lado_primero = CASE WHEN gana_azul THEN 'azul' ELSE 'rojo' END)::INT) AS victorias,
       round(AVG((lado_primero = CASE WHEN gana_azul THEN 'azul' ELSE 'rojo' END)::INT), 4) AS tasa_victoria,
       wilson_bajo(SUM((lado_primero = CASE WHEN gana_azul THEN 'azul' ELSE 'rojo' END)::INT), COUNT(*)) AS wilson_bajo,
       wilson_alto(SUM((lado_primero = CASE WHEN gana_azul THEN 'azul' ELSE 'rojo' END)::INT), COUNT(*)) AS wilson_alto
FROM primero_objetivo
WHERE n_primeros = 1 AND objetivo IN ('champion', 'tower', 'dragon', 'herald')
GROUP BY ALL
HAVING COUNT(*) >= 10
ORDER BY objetivo, trimestre;

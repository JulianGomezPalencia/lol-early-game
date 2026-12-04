-- Propósito: conciliar archivos -> partidas finales, y cuántos filtros quitaron qué (tabla escrita por extraer.py).
-- Población: todos los archivos de partida y de línea de tiempo.
-- Denominador: archivos encontrados.
-- Entrada(s) y grano: conciliacion (un paso por fila).
-- Grano de salida: una fila por paso.
-- Control / conciliación esperada: 190.432 archivos -> 181.722 partidas (1 de otra cola y 8.709 de menos de 300 s).
SELECT paso, descripcion, cantidad, cantidad - LAG(cantidad) OVER (ORDER BY paso) AS dif_con_paso_anterior
FROM conciliacion
ORDER BY paso;

-- Propósito: lista de exclusiones y verificaciones registradas en la extracción.
-- Población: todos los archivos.
-- Denominador: no aplica (conteos).
-- Entrada(s) y grano: exclusiones (un criterio por fila), verificaciones (una por fila).
-- Grano de salida: una fila por criterio.
-- Control / conciliación esperada: la suma de las exclusiones de 'partidas' = archivos - partidas finales.
SELECT orden, etapa, criterio, cantidad, motivo FROM exclusiones ORDER BY orden;

-- Propósito: verificaciones cruzadas de la extracción.
-- Población: partidas con línea de tiempo / todas.
-- Denominador: columna evaluadas.
-- Entrada(s) y grano: verificaciones (una por fila).
-- Grano de salida: una fila por verificación.
-- Control / conciliación esperada: discrepancias de asesinatos = 274 de 11.911 (2,3 %); en la muestra original, 49 de 2.820.
SELECT verificacion, evaluadas, discrepancias,
       round(100.0 * discrepancias / NULLIF(evaluadas, 0), 2) AS pct
FROM verificaciones;

-- Propósito: comprobar el grano antes de cualquier join (cada clave debe ser única en su tabla).
-- Población: todas las partidas.
-- Denominador: no aplica.
-- Entrada(s) y grano: partidas, objetivos_equipo, estado_minuto.
-- Grano de salida: una fila por tabla.
-- Control / conciliación esperada: claves repetidas = 0 en las tres tablas; filas por partida: ~16 objetivos, ~30 minutos.
SELECT 'partidas' AS tabla, 'id_partida' AS grano, COUNT(*) AS filas, COUNT(*) - COUNT(DISTINCT id_partida) AS repetidas FROM partidas
UNION ALL
SELECT 'objetivos_equipo', 'id_partida, lado, objetivo', COUNT(*),
       COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT id_partida, lado, objetivo FROM objetivos_equipo))
FROM objetivos_equipo
UNION ALL
SELECT 'estado_minuto', 'id_partida, minuto', COUNT(*),
       COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT id_partida, minuto FROM estado_minuto))
FROM estado_minuto;

-- Propósito: Pregunta 4 (opcional). ¿Se puede confiar en un "70 %"? Calibración de un modelo previo del autor al minuto 15.
-- Población: partidas de prueba de ese modelo previo (n total ~ 412, tabla ya calculada; no se reentrena aquí).
-- Denominador: partidas de cada intervalo de probabilidad predicha (n por intervalo entre 30 y 61).
-- Entrada(s) y grano: calibracion_15_original (un intervalo de probabilidad por fila; copia del agregado del modelo previo, hecha por analisis.py).
-- Grano de salida: un intervalo de 0,1 de probabilidad predicha.
-- Control / conciliación esperada: la suma de n = 412; fraccion_observada sin cambios.
-- salida: calibracion_15.csv
SELECT intervalo_inferior, intervalo_superior, n,
       round(probabilidad_media, 4) AS prob_predicha_media,
       round(fraccion_observada, 4) AS fraccion_observada,
       round(fraccion_observada - probabilidad_media, 4) AS brecha,
       wilson_bajo(round(fraccion_observada * n)::INT, n) AS wilson_bajo,
       wilson_alto(round(fraccion_observada * n)::INT, n) AS wilson_alto,
       probabilidad_media BETWEEN wilson_bajo(round(fraccion_observada * n)::INT, n)
                              AND wilson_alto(round(fraccion_observada * n)::INT, n) AS predicha_dentro_del_ic
FROM calibracion_15_original
ORDER BY intervalo_inferior;

-- Propósito: Pregunta 4. Resumen de calibración: error de calibración esperado y qué intervalos quedan fuera del IC.
-- Población: igual que la consulta anterior.
-- Denominador: n total (suma de n de los intervalos).
-- Entrada(s) y grano: calibracion_15_original (un intervalo por fila).
-- Grano de salida: una fila.
-- Control / conciliación esperada: n total = 412.
SELECT SUM(n) AS n, round(SUM(n * abs(fraccion_observada - probabilidad_media)) / SUM(n), 4) AS ece,
       max(brier) AS brier, max(intercepto) AS intercepto, max(pendiente) AS pendiente,
       COUNT(*) FILTER (WHERE NOT (probabilidad_media BETWEEN wilson_bajo(round(fraccion_observada * n)::INT, n)
                                                         AND wilson_alto(round(fraccion_observada * n)::INT, n))) AS intervalos_fuera_del_ic
FROM calibracion_15_original;

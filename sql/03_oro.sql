-- Propósito: vista auxiliar con una fila por partida y minuto en que un equipo lidera en oro (azul menos rojo distinto de 0).
-- Población: partidas con línea de tiempo y frame en ese minuto (vivas en el minuto m).
-- Denominador: filas de estado_minuto con dif_oro <> 0 (los empates se excluyen y se cuentan en el control).
-- Entrada(s) y grano: estado_minuto (partida x minuto) unida a partidas (1 fila por partida) por id_partida.
-- Grano de salida: partida x minuto (el join N:1 no multiplica filas: filas de salida = filas de estado_minuto con dif_oro <> 0).
-- Control / conciliación esperada: en el agregado completo, sin empates, n(minuto 10) = 11.808 y n(minuto 15) = 11.720.
CREATE OR REPLACE TEMP VIEW lider_oro AS
SELECT e.id_partida, e.minuto, abs(e.dif_oro) AS ventaja, e.dif_oro > 0 AS lider_azul,
       (e.dif_oro > 0) = p.gana_azul AS gana_lider, e.dif_oro AS dif_oro
FROM estado_minuto e
JOIN partidas p ON p.id_partida = e.id_partida
WHERE e.dif_oro <> 0;

-- Propósito: Pregunta 1. ¿Con qué frecuencia gana el equipo que lidera en oro, según el tamaño de la ventaja?
-- Población: partidas con línea de tiempo vivas en el minuto m (m = 5, 10, 15, 20, 25, 30).
-- Denominador: partidas de esa población con ventaja de oro distinta de 0 en el minuto m y en ese tramo.
-- Entrada(s) y grano: lider_oro (partida x minuto).
-- Grano de salida: minuto x tramo de ventaja. Las celdas con n < 10 se omiten.
-- Control / conciliación esperada: en minutos 10 y 15, cada n coincide con 04_remontadas para el mismo tramo; las victorias son complementarias.
-- salida: oro_ventaja_victoria.csv
SELECT minuto,
       CASE WHEN ventaja < 1000 THEN 0 WHEN ventaja < 2000 THEN 1000 WHEN ventaja < 3000 THEN 2000
            WHEN ventaja < 5000 THEN 3000 ELSE 5000 END AS ventaja_desde,
       CASE WHEN ventaja < 1000 THEN 1000 WHEN ventaja < 2000 THEN 2000 WHEN ventaja < 3000 THEN 3000
            WHEN ventaja < 5000 THEN 5000 ELSE NULL END AS ventaja_hasta,
       COUNT(*) AS n, SUM(gana_lider::INT) AS victorias_lider,
       round(AVG(gana_lider::INT), 4) AS tasa_lider,
       wilson_bajo(SUM(gana_lider::INT), COUNT(*)) AS wilson_bajo,
       wilson_alto(SUM(gana_lider::INT), COUNT(*)) AS wilson_alto
FROM lider_oro
WHERE minuto IN (5, 10, 15, 20, 25, 30)
GROUP BY ALL
HAVING COUNT(*) >= 10
ORDER BY minuto, ventaja_desde;

-- Propósito: Pregunta 1, curva más fina: tasa de victoria del líder por tramos de 500 de oro (0 a 5.000, y 5.000+).
-- Población: partidas con línea de tiempo vivas en el minuto m (m = 10, 15, 20).
-- Denominador: partidas de esa población con ventaja distinta de 0 en el minuto m y en el tramo.
-- Entrada(s) y grano: lider_oro (partida x minuto).
-- Grano de salida: minuto x tramo de 500. Celdas con n < 10 omitidas.
-- Control / conciliación esperada: la suma de n por minuto = n del minuto en oro_ventaja_victoria menos las celdas omitidas (0 aquí).
-- salida: oro_curva_500.csv
SELECT minuto,
       CASE WHEN ventaja >= 5000 THEN 5000 ELSE (ventaja // 500)::INT * 500 END AS ventaja_desde,
       CASE WHEN ventaja >= 5000 THEN NULL ELSE (ventaja // 500)::INT * 500 + 500 END AS ventaja_hasta,
       COUNT(*) AS n, SUM(gana_lider::INT) AS victorias_lider,
       round(AVG(gana_lider::INT), 4) AS tasa_lider,
       wilson_bajo(SUM(gana_lider::INT), COUNT(*)) AS wilson_bajo,
       wilson_alto(SUM(gana_lider::INT), COUNT(*)) AS wilson_alto
FROM lider_oro
WHERE minuto IN (10, 15, 20)
GROUP BY ALL
HAVING COUNT(*) >= 10
ORDER BY minuto, ventaja_desde;

-- Propósito: Pregunta 1, minuto a minuto: tasa de victoria del líder en oro sin importar el tamaño de la ventaja.
-- Población: partidas con línea de tiempo vivas en el minuto m (m = 1 a 35). La población se encoge con m: las partidas largas son otras.
-- Denominador: partidas de esa población con dif_oro <> 0 en el minuto m.
-- Entrada(s) y grano: lider_oro (partida x minuto).
-- Grano de salida: una fila por minuto. Minutos con n < 10 omitidos.
-- Control / conciliación esperada: en el agregado completo, n(m=10) = 11.808 con empates excluidos (ver 04_remontadas).
-- salida: oro_lider_por_minuto.csv
SELECT minuto, COUNT(*) AS n, SUM(gana_lider::INT) AS victorias_lider,
       round(AVG(gana_lider::INT), 4) AS tasa_lider,
       wilson_bajo(SUM(gana_lider::INT), COUNT(*)) AS wilson_bajo,
       wilson_alto(SUM(gana_lider::INT), COUNT(*)) AS wilson_alto
FROM lider_oro
WHERE minuto BETWEEN 1 AND 35
GROUP BY minuto
HAVING COUNT(*) >= 10
ORDER BY minuto;

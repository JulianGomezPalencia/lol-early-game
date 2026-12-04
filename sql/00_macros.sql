-- Propósito: macros compartidas (intervalo de Wilson al 95 %, z = 1,959964). Sin salida.
-- Población: no aplica (no lee tablas).
-- Denominador: no aplica.
-- Entrada(s) y grano: ninguna.
-- Grano de salida: ninguno.
-- Control / conciliación esperada: con k=583 y n=1059 da [0,5204, 0,5802] (remontadas.csv de las tablas previas: 52,04 % - 58,02 %).
CREATE OR REPLACE TEMP MACRO wilson_bajo(k, n) AS
  greatest(0.0, round(((k::DOUBLE / n + 3.8414588 / (2 * n))
         - 1.959964 * sqrt((k::DOUBLE / n) * (1 - k::DOUBLE / n) / n + 3.8414588 / (4 * n * n)))
        / (1 + 3.8414588 / n), 4));

CREATE OR REPLACE TEMP MACRO wilson_alto(k, n) AS
  least(1.0, round(((k::DOUBLE / n + 3.8414588 / (2 * n))
         + 1.959964 * sqrt((k::DOUBLE / n) * (1 - k::DOUBLE / n) / n + 3.8414588 / (4 * n * n)))
        / (1 + 3.8414588 / n), 4));

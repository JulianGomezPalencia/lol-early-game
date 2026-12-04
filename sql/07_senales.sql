-- Propósito: pregunta ampliada. ¿Qué señal temprana, medible en todas las partidas (no solo en las que tienen línea de tiempo), se asocia más con ganar, y cómo se comporta por parche y por mes? Asociación, no causa.
-- Población: ver cada consulta. Población "propia" = partidas de >= 900 s con dato de esa señal. Población "común" = partidas de >= 900 s con las 8 señales con dato y con puntaje fuera de muestra del modelo conjunto (las señales y el modelo se comparan sobre las mismas partidas).
-- Denominador: partidas de cada población. No incluye las 2.966 partidas de menos de 900 s (señales de 15 min truncadas).
-- Entrada(s) y grano: senales_tempranas (partida), senales_control (partida), partidas (partida), senales_puntaje (partida x modelo; lo escribe src/senales.py), estado_minuto (partida x minuto, solo con línea de tiempo). Todas se unen por id_partida; las claves del lado derecho son únicas (se verifica abajo), así que ningún join multiplica filas.
-- Grano de salida: señal x tramo / señal / señal x parche / señal x mes.
-- Control / conciliación esperada: la suma de n de los tramos de cada señal = n de su población propia; senales_tempranas tiene tantas filas como partidas.
-- Requiere: python src/extraer.py (crea senales_tempranas, senales_control y llama a src/senales.py, que crea senales_puntaje y senales_modelo). 00_macros.sql primero.

-- Propósito: control de grano. Cada tabla de señales tiene una fila por partida y el modelo conjunto una fila por partida y modelo.
-- Población: todas las partidas válidas.
-- Denominador: no aplica (conteos).
-- Entrada(s) y grano: partidas, senales_tempranas, senales_control, senales_puntaje.
-- Grano de salida: una fila.
-- Control / conciliación esperada: partidas = senales_tempranas = senales_control; filas_unicas = filas; puntaje = 3 x partidas de la población común.
SELECT (SELECT COUNT(*) FROM partidas) AS partidas,
       (SELECT COUNT(*) FROM senales_tempranas) AS senales_tempranas,
       (SELECT COUNT(DISTINCT id_partida) FROM senales_tempranas) AS filas_unicas,
       (SELECT COUNT(*) FROM senales_control) AS senales_control,
       (SELECT COUNT(DISTINCT id_partida) FROM senales_puntaje WHERE modelo = 'conjunto_8') AS poblacion_comun,
       (SELECT COUNT(*) FROM senales_puntaje) AS filas_puntaje;

-- Propósito: base de trabajo, una fila por partida con las columnas que se necesitan para agrupar.
-- Población: todas las partidas válidas.
-- Denominador: no aplica.
-- Entrada(s) y grano: senales_tempranas (partida) JOIN partidas (partida), 1 a 1 por id_partida.
-- Grano de salida: partida.
-- Control / conciliación esperada: 181.722 filas (las mismas que partidas).
CREATE OR REPLACE TEMP VIEW senales_base AS
SELECT s.*, p.gana_azul, p.parche, strftime(p.fecha, '%Y-%m') AS mes, p.duracion_s, p.origen_timeline
FROM senales_tempranas s
JOIN partidas p ON p.id_partida = s.id_partida;

-- Propósito: las 8 señales tempranas y los 3 puntajes conjuntos en formato largo (una fila por partida y señal con dato).
-- Población: partidas de >= 900 s con dato en esa señal. primera_torre y primera_sangre se recodifican a +1 (azul) y -1 (rojo) para tratarlas como una diferencia más; no cambia el AUC (transformación monótona).
-- Denominador: partidas de esa señal con dato (los NULL de UNPIVOT se omiten).
-- Entrada(s) y grano: senales_base (partida); senales_puntaje (partida x modelo, ya filtrado por modelo al unir).
-- Grano de salida: partida x señal.
-- Control / conciliación esperada: n por señal = 178.756 para takedowns15, cs10, jungla10 y takedown_primera_torre (duración >= 900 y sin faltantes).
CREATE OR REPLACE TEMP VIEW senales_largo AS
WITH comun AS (SELECT id_partida FROM senales_puntaje WHERE modelo = 'conjunto_8'),
largas AS (
  SELECT id_partida, gana_azul, parche, mes, senal, valor
  FROM (SELECT id_partida, gana_azul, parche, mes,
               dif_takedowns15::DOUBLE AS takedowns15, dif_cs10::DOUBLE AS cs10, dif_jungla10::DOUBLE AS jungla10,
               dif_oro_exp_linea::DOUBLE AS oro_exp_linea, dif_oro_exp_temprano::DOUBLE AS oro_exp_temprano,
               dif_takedown_primera_torre::DOUBLE AS takedown_primera_torre,
               (2 * primera_torre - 1)::DOUBLE AS primera_torre, (2 * primera_sangre - 1)::DOUBLE AS primera_sangre
        FROM senales_base WHERE duracion_s >= 900)
       UNPIVOT (valor FOR senal IN (takedowns15, cs10, jungla10, oro_exp_linea, oro_exp_temprano,
                                    takedown_primera_torre, primera_torre, primera_sangre))
  UNION ALL
  SELECT q.id_partida, b.gana_azul, b.parche, b.mes, 'modelo_' || q.modelo AS senal, q.puntaje AS valor
  FROM senales_puntaje q JOIN senales_base b ON b.id_partida = q.id_partida
)
SELECT l.*, (l.id_partida IN (SELECT id_partida FROM comun)) AS en_comun
FROM largas l;

-- Propósito: conteos de victorias y derrotas del azul por valor de cada señal (insumo del AUC: AUC = P(azul que gana tiene valor mayor que azul que pierde) + 1/2 P(empate)).
-- Población: "propia" (todas las que tienen dato, >= 900 s) para el total; "común" para el total, por parche y por mes.
-- Denominador: partidas de la población, grupo y señal.
-- Entrada(s) y grano: senales_largo (partida x señal).
-- Grano de salida: población x señal x corte x grupo x valor.
-- Control / conciliación esperada: la suma de w + l por población, señal, corte y grupo = n de esa población.
CREATE OR REPLACE TEMP VIEW valores AS
SELECT 'propia' AS poblacion, senal, 'total' AS corte, 'todas' AS grupo, valor,
       COUNT(*) FILTER (WHERE gana_azul) AS w, COUNT(*) FILTER (WHERE NOT gana_azul) AS l
FROM senales_largo GROUP BY senal, valor
UNION ALL
SELECT 'comun', senal, 'total', 'todas', valor,
       COUNT(*) FILTER (WHERE gana_azul), COUNT(*) FILTER (WHERE NOT gana_azul)
FROM senales_largo WHERE en_comun GROUP BY senal, valor
UNION ALL
SELECT 'comun', senal, 'parche', parche, valor,
       COUNT(*) FILTER (WHERE gana_azul), COUNT(*) FILTER (WHERE NOT gana_azul)
FROM senales_largo WHERE en_comun GROUP BY senal, parche, valor
UNION ALL
SELECT 'comun', senal, 'mes', mes, valor,
       COUNT(*) FILTER (WHERE gana_azul), COUNT(*) FILTER (WHERE NOT gana_azul)
FROM senales_largo WHERE en_comun GROUP BY senal, mes, valor;

-- Propósito: AUC (Mann-Whitney con rangos promedio en empates, sin scipy) por población, señal, corte y grupo, calculado en SQL.
-- Población: la de cada fila de `valores`.
-- Denominador: pares (partida ganada por el azul, partida perdida por el azul) = n_azul x n_rojo.
-- Entrada(s) y grano: valores (población x señal x corte x grupo x valor).
-- Grano de salida: población x señal x corte x grupo.
-- Control / conciliación esperada: AUC de takedowns15 en la población propia ≈ 0,753 (explore.md, cálculo independiente en pandas); 0,5 = sin información.
CREATE OR REPLACE TEMP VIEW auc_grupo AS
WITH acum AS (
  SELECT *, COALESCE(SUM(l) OVER (PARTITION BY poblacion, senal, corte, grupo ORDER BY valor
                                  ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS l_menor
  FROM valores)
SELECT poblacion, senal, corte, grupo,
       (SUM(w) + SUM(l))::BIGINT AS n, SUM(w)::BIGINT AS n_azul_gana, SUM(l)::BIGINT AS n_rojo_gana,
       COUNT(*) AS valores_distintos,
       SUM(w * (l_menor + 0.5 * l))::DOUBLE / (SUM(w)::DOUBLE * SUM(l)::DOUBLE) AS auc,
       SUM(w * l)::DOUBLE / (SUM(w)::DOUBLE * SUM(l)::DOUBLE) AS prop_pares_empatados
FROM acum
GROUP BY poblacion, senal, corte, grupo;

-- Propósito: cobertura de cada señal: cuántas partidas tienen dato y por qué faltan (NULL declarado en la tabla).
-- Población: todas las partidas válidas.
-- Denominador: 181.722 partidas válidas.
-- Entrada(s) y grano: senales_tempranas (partida); senales_control (partida).
-- Grano de salida: una fila por señal (8 tempranas + 9 de control).
-- Control / conciliación esperada: con_dato + sin_clave + otro_motivo = n_partidas en cada fila.
-- salida: senales_cobertura.csv
SELECT 'temprana' AS tipo, 'takedowns15' AS senal, 'takedownsFirstXMinutes' AS clave_riot, COUNT(*) AS n_partidas,
       COUNT(dif_takedowns15) AS con_dato, COUNT(*) FILTER (WHERE n_takedowns15 < 10) AS sin_clave,
       COUNT(*) FILTER (WHERE n_takedowns15 = 10 AND dif_takedowns15 IS NULL) AS otro_motivo,
       'otro_motivo = duración < 900 s' AS nota
FROM senales_tempranas
UNION ALL
SELECT 'temprana', 'cs10', 'laneMinionsFirst10Minutes', COUNT(*), COUNT(dif_cs10),
       COUNT(*) FILTER (WHERE n_cs10 < 10), COUNT(*) FILTER (WHERE n_cs10 = 10 AND dif_cs10 IS NULL), 'otro_motivo = duración < 600 s'
FROM senales_tempranas
UNION ALL
SELECT 'temprana', 'jungla10', 'jungleCsBefore10Minutes', COUNT(*), COUNT(dif_jungla10),
       COUNT(*) FILTER (WHERE n_jungla10 < 10), COUNT(*) FILTER (WHERE n_jungla10 = 10 AND dif_jungla10 IS NULL), 'otro_motivo = duración < 600 s'
FROM senales_tempranas
UNION ALL
SELECT 'temprana', 'oro_exp_linea', 'laningPhaseGoldExpAdvantage', COUNT(*), COUNT(dif_oro_exp_linea),
       COUNT(*) FILTER (WHERE n_oro_exp_linea < 10), COUNT(*) FILTER (WHERE n_oro_exp_linea = 10 AND dif_oro_exp_linea IS NULL),
       'otro_motivo = duración < 900 s; momento exacto no verificado contra timelines'
FROM senales_tempranas
UNION ALL
SELECT 'temprana', 'oro_exp_temprano', 'earlyLaningPhaseGoldExpAdvantage', COUNT(*), COUNT(dif_oro_exp_temprano),
       COUNT(*) FILTER (WHERE n_oro_exp_temprano < 10), COUNT(*) FILTER (WHERE n_oro_exp_temprano = 10 AND dif_oro_exp_temprano IS NULL),
       'otro_motivo = duración < 600 s'
FROM senales_tempranas
UNION ALL
SELECT 'temprana', 'takedown_primera_torre', 'takedownOnFirstTurret', COUNT(*), COUNT(dif_takedown_primera_torre),
       COUNT(*) FILTER (WHERE n_takedown_primera_torre < 10), COUNT(*) FILTER (WHERE n_takedown_primera_torre = 10 AND dif_takedown_primera_torre IS NULL),
       'sin ventana de duración'
FROM senales_tempranas
UNION ALL
SELECT 'temprana', 'primera_torre', 'firstTurretKilled', COUNT(*), COUNT(primera_torre),
       COUNT(*) FILTER (WHERE n_primera_torre < 10), COUNT(*) FILTER (WHERE n_primera_torre = 10 AND primera_torre IS NULL),
       'otro_motivo = ningún equipo tumbó torre o los dos'
FROM senales_tempranas
UNION ALL
SELECT 'temprana', 'primera_sangre', 'firstBloodKill (campo del participante)', COUNT(*), COUNT(primera_sangre),
       COUNT(*) FILTER (WHERE n_primera_sangre < 10), COUNT(*) FILTER (WHERE n_primera_sangre = 10 AND primera_sangre IS NULL),
       'otro_motivo = nadie hizo primera sangre o los dos'
FROM senales_tempranas
UNION ALL
SELECT 'control', 'placas_torre', 'turretPlatesTaken', COUNT(*), COUNT(dif_placas_torre), COUNT(*) - COUNT(dif_placas_torre), 0, 'sin_clave = algún jugador sin la clave' FROM senales_control
UNION ALL
SELECT 'control', 'oro_por_min', 'goldPerMinute', COUNT(*), COUNT(dif_oro_por_min), COUNT(*) - COUNT(dif_oro_por_min), 0, 'sin_clave = algún jugador sin la clave' FROM senales_control
UNION ALL
SELECT 'control', 'torres_takedown', 'turretTakedowns', COUNT(*), COUNT(dif_torres_takedown), COUNT(*) - COUNT(dif_torres_takedown), 0, 'sin_clave = algún jugador sin la clave' FROM senales_control
UNION ALL
SELECT 'control', 'solo_kills', 'soloKills', COUNT(*), COUNT(dif_solo_kills), COUNT(*) - COUNT(dif_solo_kills), 0, 'sin_clave = algún jugador sin la clave' FROM senales_control
UNION ALL
SELECT 'control', 'scuttle', 'scuttleCrabKills', COUNT(*), COUNT(dif_scuttle), COUNT(*) - COUNT(dif_scuttle), 0, 'sin_clave = algún jugador sin la clave' FROM senales_control
UNION ALL
SELECT 'control', 'max_ventaja_cs', 'maxCsAdvantageOnLaneOpponent', COUNT(*), COUNT(dif_max_ventaja_cs), COUNT(*) - COUNT(dif_max_ventaja_cs), 0, 'sin_clave = algún jugador sin la clave' FROM senales_control
UNION ALL
SELECT 'control', 'max_ventaja_nivel', 'maxLevelLeadLaneOpponent', COUNT(*), COUNT(dif_max_ventaja_nivel), COUNT(*) - COUNT(dif_max_ventaja_nivel), 0, 'sin_clave = algún jugador sin la clave' FROM senales_control
UNION ALL
SELECT 'control', 'quick_first_turret', 'quickFirstTurret', COUNT(*), COUNT(dif_quick_first_turret), COUNT(*) - COUNT(dif_quick_first_turret), 0, 'sin_clave = algún jugador sin la clave' FROM senales_control
UNION ALL
SELECT 'control', 'aces15', 'acesBefore15Minutes', COUNT(*), COUNT(dif_aces15), COUNT(*) - COUNT(dif_aces15), 0, 'sin_clave = algún jugador sin la clave' FROM senales_control;

-- Propósito: tramos de cada señal (azul − rojo). `desde` incluido, `hasta` excluido; las diferencias son enteros, así que los límites van en el entero siguiente (p. ej. '<= -20' es valor < -19).
-- Población: tabla auxiliar, sin datos de partidas.
-- Denominador: no aplica.
-- Entrada(s) y grano: ninguna.
-- Grano de salida: señal x tramo.
-- Control / conciliación esperada: los tramos de cada señal cubren todo el rango sin huecos ni solapes (la suma de n de la consulta siguiente = n de la población propia).
CREATE OR REPLACE TEMP TABLE tramos_senal (senal VARCHAR, orden INTEGER, desde DOUBLE, hasta DOUBLE, etiqueta VARCHAR);

INSERT INTO tramos_senal VALUES
 ('takedowns15', 1, -1e9, -19, '<= -20'), ('takedowns15', 2, -19, -9, '-19 a -10'), ('takedowns15', 3, -9, -3, '-9 a -4'),
 ('takedowns15', 4, -3, 4, '-3 a 3'), ('takedowns15', 5, 4, 10, '4 a 9'), ('takedowns15', 6, 10, 20, '10 a 19'), ('takedowns15', 7, 20, 1e9, '>= 20'),
 ('cs10', 1, -1e9, -39, '<= -40'), ('cs10', 2, -39, -19, '-39 a -20'), ('cs10', 3, -19, -7, '-19 a -8'),
 ('cs10', 4, -7, 8, '-7 a 7'), ('cs10', 5, 8, 20, '8 a 19'), ('cs10', 6, 20, 40, '20 a 39'), ('cs10', 7, 40, 1e9, '>= 40'),
 ('jungla10', 1, -1e9, -19, '<= -20'), ('jungla10', 2, -19, -9, '-19 a -10'), ('jungla10', 3, -9, -3, '-9 a -4'),
 ('jungla10', 4, -3, 4, '-3 a 3'), ('jungla10', 5, 4, 10, '4 a 9'), ('jungla10', 6, 10, 20, '10 a 19'), ('jungla10', 7, 20, 1e9, '>= 20'),
 ('oro_exp_linea', 1, -1e9, -2, '<= -3'), ('oro_exp_linea', 2, -2, -1, '-2'), ('oro_exp_linea', 3, -1, 0, '-1'), ('oro_exp_linea', 4, 0, 1, '0'),
 ('oro_exp_linea', 5, 1, 2, '1'), ('oro_exp_linea', 6, 2, 3, '2'), ('oro_exp_linea', 7, 3, 1e9, '>= 3'),
 ('oro_exp_temprano', 1, -1e9, -2, '<= -3'), ('oro_exp_temprano', 2, -2, -1, '-2'), ('oro_exp_temprano', 3, -1, 0, '-1'), ('oro_exp_temprano', 4, 0, 1, '0'),
 ('oro_exp_temprano', 5, 1, 2, '1'), ('oro_exp_temprano', 6, 2, 3, '2'), ('oro_exp_temprano', 7, 3, 1e9, '>= 3'),
 ('takedown_primera_torre', 1, -1e9, -1, '<= -2'), ('takedown_primera_torre', 2, -1, 0, '-1'), ('takedown_primera_torre', 3, 0, 1, '0'),
 ('takedown_primera_torre', 4, 1, 2, '1'), ('takedown_primera_torre', 5, 2, 1e9, '>= 2'),
 ('primera_torre', 1, -1e9, 0, 'la logra el rojo'), ('primera_torre', 2, 0, 1e9, 'la logra el azul'),
 ('primera_sangre', 1, -1e9, 0, 'la logra el rojo'), ('primera_sangre', 2, 0, 1e9, 'la logra el azul');

-- Propósito: (a) tasa de victoria del azul por tramo de cada señal temprana (azul − rojo).
-- Población: partidas de >= 900 s con dato en esa señal (población propia).
-- Denominador: partidas del tramo; la tasa es victorias del azul / partidas del tramo. Las celdas con n < 10 se omiten.
-- Entrada(s) y grano: senales_largo (partida x señal) JOIN tramos_senal (señal x tramo): cada valor cae en un solo tramo, así que no multiplica filas.
-- Grano de salida: señal x tramo.
-- Control / conciliación esperada: la suma de n de cada señal = n de su población propia (consulta de control más abajo). La tasa sube con el tramo si la señal se asocia con ganar.
-- salida: senales_tramos.csv
SELECT t.senal, t.orden AS tramo, t.etiqueta, COUNT(*) AS n,
       COUNT(*) FILTER (WHERE l.gana_azul) AS victorias_azul,
       round(AVG(l.gana_azul::INT), 4) AS tasa_azul,
       wilson_bajo(COUNT(*) FILTER (WHERE l.gana_azul)::BIGINT, COUNT(*)::BIGINT) AS wilson_bajo,
       wilson_alto(COUNT(*) FILTER (WHERE l.gana_azul)::BIGINT, COUNT(*)::BIGINT) AS wilson_alto
FROM senales_largo l
JOIN tramos_senal t ON t.senal = l.senal AND l.valor >= t.desde AND l.valor < t.hasta
GROUP BY t.senal, t.orden, t.etiqueta
HAVING COUNT(*) >= 10
ORDER BY t.senal, t.orden;

-- Propósito: control de los tramos: ninguna partida se pierde ni se cuenta dos veces.
-- Población: la propia de cada señal.
-- Denominador: partidas con dato de la señal (>= 900 s).
-- Entrada(s) y grano: senales_largo, tramos_senal.
-- Grano de salida: una fila por señal.
-- Control / conciliación esperada: diferencia = 0 en todas las filas.
SELECT l0.senal, l0.n AS n_senal, c.n AS n_en_tramos, l0.n - c.n AS diferencia
FROM (SELECT senal, COUNT(*) AS n FROM senales_largo WHERE senal NOT LIKE 'modelo_%' GROUP BY senal) l0
JOIN (SELECT t.senal, COUNT(*) AS n
      FROM senales_largo x JOIN tramos_senal t ON t.senal = x.senal AND x.valor >= t.desde AND x.valor < t.hasta
      GROUP BY t.senal) c ON c.senal = l0.senal
ORDER BY l0.senal;

-- Propósito: (b) AUC de cada señal temprana por separado y de los tres modelos conjuntos, y qué tanto pesan los empates.
-- Población: "propia" (>= 900 s con dato en la señal) y "común" (>= 900 s con las 8 señales con dato; es la población del modelo conjunto).
-- Denominador: pares (azul gana, azul pierde) de la población; n es el número de partidas.
-- Entrada(s) y grano: auc_grupo (población x señal x corte x grupo), corte = total.
-- Grano de salida: señal; columnas por población.
-- Control / conciliación esperada: modelo_conjunto_8 ≈ 0,79 y takedowns15 ≈ 0,75 (explore.md); con muchos empates (oro_exp_linea) el AUC univariado es menos informativo de lo que parece.
-- salida: senales_auc.csv
SELECT p.senal,
       CASE WHEN p.senal LIKE 'modelo_%' THEN 'conjunta (fuera de muestra, 5 particiones)' ELSE 'temprana univariada' END AS tipo,
       p.n AS n_propia, round(p.auc, 4) AS auc_propia, round(p.prop_pares_empatados, 4) AS pares_empatados_propia,
       c.n AS n_comun, round(c.auc, 4) AS auc_comun, round(c.prop_pares_empatados, 4) AS pares_empatados_comun,
       c.valores_distintos
FROM auc_grupo p
JOIN auc_grupo c ON c.senal = p.senal AND c.corte = 'total' AND c.poblacion = 'comun'
WHERE p.corte = 'total' AND p.poblacion = 'propia'
ORDER BY (p.senal LIKE 'modelo_%') DESC, c.auc DESC;

-- Propósito: calibración del modelo conjunto de 8 señales por decil de probabilidad predicha (fuera de muestra).
-- Población: población común (>= 900 s con las 8 señales con dato).
-- Denominador: partidas del decil; la tasa observada es victorias del azul / partidas del decil.
-- Entrada(s) y grano: senales_puntaje (partida x modelo) JOIN partidas (partida).
-- Grano de salida: modelo x decil.
-- Control / conciliación esperada: la suma de n por modelo = población común; brecha cercana a 0 si el modelo está calibrado.
-- salida: senales_calibracion_conjunta.csv
WITH d AS (
  SELECT q.modelo, q.puntaje, p.gana_azul,
         NTILE(10) OVER (PARTITION BY q.modelo ORDER BY q.puntaje, q.id_partida) AS decil
  FROM senales_puntaje q JOIN partidas p ON p.id_partida = q.id_partida)
SELECT modelo, decil, COUNT(*) AS n,
       round(AVG(puntaje), 4) AS prob_predicha_media,
       round(AVG(gana_azul::INT), 4) AS tasa_observada,
       round(AVG(gana_azul::INT) - AVG(puntaje), 4) AS brecha,
       wilson_bajo(SUM(gana_azul::BIGINT)::BIGINT, COUNT(*)::BIGINT) AS wilson_bajo,
       wilson_alto(SUM(gana_azul::BIGINT)::BIGINT, COUNT(*)::BIGINT) AS wilson_alto
FROM d
GROUP BY modelo, decil
HAVING COUNT(*) >= 10
ORDER BY modelo, decil;

-- Propósito: coeficientes estandarizados del modelo conjunto (ajuste con todas las partidas de la población común). Asociación, no efecto: con señales muy correlacionadas el coeficiente individual no se interpreta solo.
-- Población: población común.
-- Denominador: n de la población común.
-- Entrada(s) y grano: senales_modelo (modelo x variable).
-- Grano de salida: modelo x variable.
-- Control / conciliación esperada: n igual a la población común; coeficiente de takedowns15 el mayor en conjunto_8 (explore.md: 0,73).
-- salida: senales_modelo_coef.csv
SELECT modelo, variable, round(coef_estandarizado, 4) AS coef_por_desviacion, round(exp(coef_estandarizado), 4) AS razon_de_momios_por_desviacion, n
FROM senales_modelo
WHERE variable <> '(intercepto)'
ORDER BY modelo, abs(coef_estandarizado) DESC;

-- Propósito: (c) AUC por parche de cada señal y de los modelos conjuntos, para ver si la asociación cambia con el parche.
-- Población: población común, solo parches con >= 1.000 partidas (el resto no da un AUC estable).
-- Denominador: pares (azul gana, azul pierde) del parche; n es el número de partidas del parche.
-- Entrada(s) y grano: auc_grupo (población común x señal x parche).
-- Grano de salida: señal x parche.
-- Control / conciliación esperada: modelo_conjunto_8 entre 0,788 y 0,798 en los 7 parches con >= 1.000 partidas (explore.md).
-- salida: senales_auc_parche.csv
SELECT senal, grupo AS parche, n, round(auc, 4) AS auc
FROM auc_grupo
WHERE poblacion = 'comun' AND corte = 'parche' AND n >= 1000
ORDER BY CAST(split_part(grupo, '.', 1) AS INTEGER), CAST(split_part(grupo, '.', 2) AS INTEGER), senal;

-- Propósito: (c) AUC por mes de cada señal y de los modelos conjuntos, para ver si la asociación cambia en el tiempo.
-- Población: población común, solo meses con >= 1.000 partidas.
-- Denominador: pares (azul gana, azul pierde) del mes; n es el número de partidas del mes.
-- Entrada(s) y grano: auc_grupo (población común x señal x mes).
-- Grano de salida: señal x mes.
-- Control / conciliación esperada: modelo_conjunto_8 entre 0,785 (ago) y 0,796 (nov) en 2026 (explore.md).
-- salida: senales_auc_mes.csv
SELECT senal, grupo AS mes, n, round(auc, 4) AS auc
FROM auc_grupo
WHERE poblacion = 'comun' AND corte = 'mes' AND n >= 1000
ORDER BY grupo, senal;

-- Propósito: (c) tasa de victoria del equipo que va delante en cada señal, por parche y por mes. Complementa el AUC con una cifra directa.
-- Población: población común, partidas con señal distinta de 0 (hay un equipo delante); parches y meses con >= 1.000 partidas con equipo delante.
-- Denominador: partidas con equipo delante en esa señal y grupo. El equipo delante es el de valor > 0 (azul) o < 0 (rojo); gana si coincide con gana_azul.
-- Entrada(s) y grano: senales_largo (partida x señal), solo señales univariadas.
-- Grano de salida: señal x corte (parche o mes) x grupo.
-- Control / conciliación esperada: tasa > 0,5 en todos los grupos; el denominador excluye los empates en 0.
-- salida: senales_lider_tiempo.csv
SELECT senal, corte, grupo, COUNT(*) AS n_con_lider,
       round(AVG(((valor > 0) = gana_azul)::INT), 4) AS tasa_lider_gana,
       wilson_bajo(SUM(((valor > 0) = gana_azul)::BIGINT)::BIGINT, COUNT(*)::BIGINT) AS wilson_bajo,
       wilson_alto(SUM(((valor > 0) = gana_azul)::BIGINT)::BIGINT, COUNT(*)::BIGINT) AS wilson_alto
FROM (SELECT senal, 'parche' AS corte, parche AS grupo, valor, gana_azul FROM senales_largo
      WHERE en_comun AND valor <> 0 AND senal NOT LIKE 'modelo_%'
      UNION ALL
      SELECT senal, 'mes', mes, valor, gana_azul FROM senales_largo
      WHERE en_comun AND valor <> 0 AND senal NOT LIKE 'modelo_%') t
GROUP BY senal, corte, grupo
HAVING COUNT(*) >= 1000
ORDER BY senal, corte, grupo;

-- Propósito: (d) comparar las señales tempranas con el oro de las líneas de tiempo SOBRE LAS MISMAS PARTIDAS, separando la muestra original (2 semanas, 2 parches, no aleatoria) de la aleatoria.
-- Población: partidas con línea de tiempo (origen_timeline no NULL), con frames en los minutos 10 y 15, >= 900 s y las 8 señales con dato (población común). Cada origen se reporta aparte.
-- Denominador: partidas de cada origen que cumplen todo lo anterior; n igual para todas las señales de un origen.
-- Entrada(s) y grano: estado_minuto (partida x minuto, filtrado a un minuto por vez: 1 fila por partida), senales_largo (partida x señal), partidas.
-- Grano de salida: origen x señal.
-- Control / conciliación esperada: oro_min15 ≈ 0,80 y oro_min10 ≈ 0,73 en la muestra original (README); el modelo conjunto sobre la misma muestra queda por debajo del oro al minuto 15. No se mezclan los dos orígenes.
-- salida: senales_vs_oro_timelines.csv
WITH base AS (
  SELECT p.id_partida, p.origen_timeline AS origen, p.gana_azul
  FROM partidas p
  WHERE p.origen_timeline IS NOT NULL AND p.duracion_s >= 900
    AND p.id_partida IN (SELECT id_partida FROM senales_puntaje WHERE modelo = 'conjunto_8')
    AND p.id_partida IN (SELECT id_partida FROM estado_minuto WHERE minuto = 10)
    AND p.id_partida IN (SELECT id_partida FROM estado_minuto WHERE minuto = 15)),
largo AS (
  SELECT b.origen, 'oro_min10' AS senal, e.dif_oro::DOUBLE AS valor, b.gana_azul
  FROM base b JOIN estado_minuto e ON e.id_partida = b.id_partida AND e.minuto = 10
  UNION ALL
  SELECT b.origen, 'oro_min15', e.dif_oro::DOUBLE, b.gana_azul
  FROM base b JOIN estado_minuto e ON e.id_partida = b.id_partida AND e.minuto = 15
  UNION ALL
  SELECT b.origen, s.senal, s.valor, b.gana_azul
  FROM base b JOIN senales_largo s ON s.id_partida = b.id_partida
  WHERE s.senal IN ('takedowns15', 'cs10', 'oro_exp_linea', 'modelo_conjunto_8', 'modelo_sin_torre_sangre')),
v AS (
  SELECT origen, senal, valor, COUNT(*) FILTER (WHERE gana_azul) AS w, COUNT(*) FILTER (WHERE NOT gana_azul) AS l
  FROM largo GROUP BY origen, senal, valor),
acum AS (
  SELECT *, COALESCE(SUM(l) OVER (PARTITION BY origen, senal ORDER BY valor ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS l_menor
  FROM v)
SELECT origen, senal, (SUM(w) + SUM(l))::BIGINT AS n,
       round(SUM(w * (l_menor + 0.5 * l))::DOUBLE / (SUM(w)::DOUBLE * SUM(l)::DOUBLE), 4) AS auc
FROM acum
GROUP BY origen, senal
HAVING SUM(w) + SUM(l) >= 10
ORDER BY origen, auc DESC;

-- Propósito: SECCIÓN DE CONTROLES DE FUGA. Las señales "tempranas" y las de control en formato largo, con la duración de la partida, para mostrar cuáles se acumulan con el tiempo de juego.
-- Población: partidas de >= 900 s con dato en la señal (población propia de cada señal).
-- Denominador: partidas de cada señal con dato.
-- Entrada(s) y grano: senales_base / senales_control (partida) con partidas; UNPIVOT a partida x señal.
-- Grano de salida: partida x señal (tipo: temprana | fuga | sin_informacion).
-- Control / conciliación esperada: n de las tempranas igual que en senales_largo; n de las de control = 181.722 menos las de menos de 900 s y las de clave faltante.
CREATE OR REPLACE TEMP VIEW fuga_largo AS
WITH c AS (
  SELECT id_partida, duracion_s, gana_azul, 'fuga' AS tipo, senal, valor
  FROM (SELECT s.id_partida, b.duracion_s, b.gana_azul,
               s.dif_placas_torre::DOUBLE AS placas_torre, s.dif_oro_por_min::DOUBLE AS oro_por_min,
               s.dif_torres_takedown::DOUBLE AS torres_takedown, s.dif_solo_kills::DOUBLE AS solo_kills,
               s.dif_scuttle::DOUBLE AS scuttle, s.dif_max_ventaja_cs::DOUBLE AS max_ventaja_cs,
               s.dif_max_ventaja_nivel::DOUBLE AS max_ventaja_nivel,
               s.dif_quick_first_turret::DOUBLE AS quick_first_turret, s.dif_aces15::DOUBLE AS aces15
        FROM senales_control s JOIN senales_base b ON b.id_partida = s.id_partida
        WHERE b.duracion_s >= 900)
       UNPIVOT (valor FOR senal IN (placas_torre, oro_por_min, torres_takedown, solo_kills, scuttle,
                                    max_ventaja_cs, max_ventaja_nivel, quick_first_turret, aces15))),
t AS (
  SELECT l.id_partida, b.duracion_s, l.gana_azul, 'temprana' AS tipo, l.senal, l.valor
  FROM senales_largo l JOIN senales_base b ON b.id_partida = l.id_partida
  WHERE l.senal NOT LIKE 'modelo_%')
SELECT id_partida, duracion_s, gana_azul,
       CASE WHEN senal IN ('quick_first_turret', 'aces15') THEN 'sin_informacion'
            WHEN tipo = 'temprana' THEN 'temprana' ELSE 'fuga' END AS tipo,
       senal, valor,
       CASE WHEN duracion_s < 1500 THEN '1_900-1499 s' WHEN duracion_s < 2100 THEN '2_1500-2099 s' ELSE '3_2100+ s' END AS banda
FROM (SELECT * FROM c UNION ALL SELECT * FROM t);

-- Propósito: SECCIÓN DE CONTROLES DE FUGA, AUC y magnitud media por banda de duración, para tempranas y de control. Lectura: la duración NO separa fuga de señal temprana (el AUC de ambas cae en partidas largas, porque en una partida corta la ventaja ya la decide); lo que separa es la definición del campo (eventos hasta el minuto 49 en turretPlatesTaken, promedio de toda la partida en goldPerMinute) y un AUC casi 1. Además, condicionar a la duración usa un dato posterior al resultado: la tabla describe, no estima un efecto.
-- Población: partidas de >= 900 s con dato en la señal.
-- Denominador: pares (azul gana, azul pierde) de cada señal y banda; n es el número de partidas.
-- Entrada(s) y grano: fuga_largo (partida x señal).
-- Grano de salida: señal x banda (más una banda 'total').
-- Control / conciliación esperada: total: placas_torre 0,969, torres_takedown 0,994 y oro_por_min 0,997 (explore.md: 0,97 / 0,99 / 0,997); takedowns15 0,753 y cs10 0,651 en el total.
-- salida: senales_fuga.csv
WITH v AS (
  SELECT tipo, senal, banda, valor, COUNT(*) FILTER (WHERE gana_azul) AS w, COUNT(*) FILTER (WHERE NOT gana_azul) AS l
  FROM fuga_largo GROUP BY tipo, senal, banda, valor
  UNION ALL
  SELECT tipo, senal, 'total', valor, COUNT(*) FILTER (WHERE gana_azul), COUNT(*) FILTER (WHERE NOT gana_azul)
  FROM fuga_largo GROUP BY tipo, senal, valor),
acum AS (
  SELECT *, COALESCE(SUM(l) OVER (PARTITION BY senal, banda ORDER BY valor ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS l_menor
  FROM v)
SELECT tipo, senal, banda, (SUM(w) + SUM(l))::BIGINT AS n,
       round(SUM(w * (l_menor + 0.5 * l))::DOUBLE / (SUM(w)::DOUBLE * SUM(l)::DOUBLE), 4) AS auc,
       round(SUM((w + l) * abs(valor))::DOUBLE / SUM(w + l), 3) AS magnitud_media_abs,
       round(SUM(w * l)::DOUBLE / (SUM(w)::DOUBLE * SUM(l)::DOUBLE), 4) AS pares_empatados,
       round(SUM(CASE WHEN valor = 0 THEN w + l ELSE 0 END)::DOUBLE / SUM(w + l), 4) AS proporcion_en_cero
FROM acum
GROUP BY tipo, senal, banda
HAVING SUM(w) + SUM(l) >= 10
ORDER BY CASE tipo WHEN 'temprana' THEN 1 WHEN 'fuga' THEN 2 ELSE 3 END, senal, banda;

-- Propósito: SECCIÓN DE CONTROLES DE FUGA, por qué cada señal de control se excluye de "tempranas".
-- Población: tabla auxiliar.
-- Denominador: no aplica.
-- Entrada(s) y grano: ninguna (texto declarado a partir de explore.md, verificado contra 400 timelines en esa exploración).
-- Grano de salida: una fila por señal de control.
-- Control / conciliación esperada: las 9 señales de control de senales_control, una fila cada una.
-- salida: senales_fuga_motivos.csv
SELECT * FROM (VALUES
 ('placas_torre', 'turretPlatesTaken', 'fuga', 'No es temprana: hay eventos TURRET_PLATE_DESTROYED hasta el minuto 49 y el campo suma más que los eventos de placas (79 contra 56 por partida): cuenta estructuras de toda la partida.'),
 ('oro_por_min', 'goldPerMinute', 'fuga', 'Promedio de oro de toda la partida: contiene el resultado (el equipo que gana acumula más oro hasta el final).'),
 ('torres_takedown', 'turretTakedowns', 'fuga', 'Torres derribadas en toda la partida: el equipo que gana destruye más.'),
 ('solo_kills', 'soloKills', 'fuga', 'Total de toda la partida, no del inicio.'),
 ('scuttle', 'scuttleCrabKills', 'fuga', 'Total de toda la partida.'),
 ('max_ventaja_cs', 'maxCsAdvantageOnLaneOpponent', 'fuga', 'Máximo de toda la partida; por nombre y AUC, no verificado contra timelines.'),
 ('max_ventaja_nivel', 'maxLevelLeadLaneOpponent', 'fuga', 'Máximo de toda la partida; por nombre y AUC, no verificado contra timelines.'),
 ('quick_first_turret', 'quickFirstTurret', 'sin_informacion', 'Temprana pero casi siempre 0 (~0,2 % de los jugadores): AUC cercano a 0,5.'),
 ('aces15', 'acesBefore15Minutes', 'sin_informacion', 'Temprana pero casi siempre 0: no sirve como señal.')
) AS t(senal, clave_riot, tipo, motivo);

-- Propósito: SECCIÓN DE CONTROLES DE FUGA, AUC de cada señal de control sola frente al del modelo conjunto de tempranas, sobre las mismas partidas. Una "señal temprana" contaminada con una de estas aparentaría un AUC de 0,93 a 0,997 en vez de 0,79. (El AUC conjunto de tempranas + control no se calcula aquí.)
-- Población: población común (>= 900 s con las 8 señales con dato) y con dato en la señal de control.
-- Denominador: pares (azul gana, azul pierde) de esa población.
-- Entrada(s) y grano: senales_control (partida) JOIN senales_puntaje conjunto_8 (partida; 1 fila por partida al filtrar el modelo) JOIN partidas (partida).
-- Grano de salida: una fila por señal de control.
-- Control / conciliación esperada: n de cada fila <= población común; el AUC de las señales de control de fuga es mayor que el del modelo conjunto de tempranas (0,79) y las de sin_informacion quedan cerca de 0,5.
-- salida: senales_fuga_vs_conjunto.csv
WITH base AS (
  SELECT c.*, p.gana_azul
  FROM senales_control c
  JOIN senales_puntaje q ON q.id_partida = c.id_partida AND q.modelo = 'conjunto_8'
  JOIN partidas p ON p.id_partida = c.id_partida),
largo AS (
  SELECT senal, valor, gana_azul
  FROM (SELECT gana_azul, dif_placas_torre::DOUBLE AS placas_torre, dif_oro_por_min::DOUBLE AS oro_por_min,
               dif_torres_takedown::DOUBLE AS torres_takedown, dif_solo_kills::DOUBLE AS solo_kills, dif_scuttle::DOUBLE AS scuttle,
               dif_max_ventaja_cs::DOUBLE AS max_ventaja_cs, dif_max_ventaja_nivel::DOUBLE AS max_ventaja_nivel,
               dif_quick_first_turret::DOUBLE AS quick_first_turret, dif_aces15::DOUBLE AS aces15 FROM base)
       UNPIVOT (valor FOR senal IN (placas_torre, oro_por_min, torres_takedown, solo_kills, scuttle, max_ventaja_cs,
                                    max_ventaja_nivel, quick_first_turret, aces15))),
v AS (SELECT senal, valor, COUNT(*) FILTER (WHERE gana_azul) AS w, COUNT(*) FILTER (WHERE NOT gana_azul) AS l FROM largo GROUP BY senal, valor),
acum AS (SELECT *, COALESCE(SUM(l) OVER (PARTITION BY senal ORDER BY valor ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS l_menor FROM v)
SELECT senal, (SUM(w) + SUM(l))::BIGINT AS n,
       round(SUM(w * (l_menor + 0.5 * l))::DOUBLE / (SUM(w)::DOUBLE * SUM(l)::DOUBLE), 4) AS auc_control,
       (SELECT round(auc, 4) FROM auc_grupo WHERE poblacion = 'comun' AND corte = 'total' AND senal = 'modelo_conjunto_8') AS auc_conjunto_tempranas
FROM acum
GROUP BY senal
HAVING SUM(w) + SUM(l) >= 10
ORDER BY auc_control DESC;

-- Propósito: concordancia de las banderas de equipo con los objetivos oficiales (control de definición).
-- Población: todas las partidas válidas con bandera de un solo equipo y objetivo con un solo 'primero'.
-- Denominador: partidas con dato en ambos lados (comparables).
-- Entrada(s) y grano: senales_tempranas (partida) y objetivos_equipo agregado a partida x objetivo antes de unir (2 filas de lado -> 1).
-- Grano de salida: una fila por señal.
-- Control / conciliación esperada: primera_sangre coincide al 100 %; primera_torre difiere en ~1 % (challenges.firstTurretKilled no es idéntico a objectives.tower.first).
WITH obj AS (
  SELECT id_partida, objetivo,
         MAX(CASE WHEN primero THEN (lado = 'azul')::INT END) AS primero_azul,
         SUM(primero::INT) AS n_primeros
  FROM objetivos_equipo WHERE objetivo IN ('tower', 'champion') GROUP BY id_partida, objetivo)
SELECT 'primera_torre' AS senal, COUNT(*) AS comparables, COUNT(*) FILTER (WHERE s.primera_torre <> o.primero_azul) AS discrepancias
FROM senales_tempranas s JOIN obj o ON o.id_partida = s.id_partida AND o.objetivo = 'tower' AND o.n_primeros = 1
WHERE s.primera_torre IS NOT NULL
UNION ALL
SELECT 'primera_sangre', COUNT(*), COUNT(*) FILTER (WHERE s.primera_sangre <> o.primero_azul)
FROM senales_tempranas s JOIN obj o ON o.id_partida = s.id_partida AND o.objetivo = 'champion' AND o.n_primeros = 1
WHERE s.primera_sangre IS NOT NULL;

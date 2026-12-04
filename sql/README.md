# Convención de consultas SQL

Archivos numerados, uno por paso: `01_perfilado.sql`, `02_...sql`, …

## Cabecera obligatoria en cada consulta

```sql
-- Propósito:
-- Población: todas las partidas / partidas con línea de tiempo / partidas vivas en el minuto m
-- Denominador:
-- Entrada(s) y grano:
-- Grano de salida:
-- Control / conciliación esperada:
```

Cada consulta declara su población y su denominador: no es lo mismo todas las partidas (~180 mil) que las que tienen línea de tiempo (miles) o las que siguen en pie en el minuto m.

## Antes de dar por buena una consulta

- [ ] Conté las filas antes y después de cada join.
- [ ] ¿La clave del lado derecho es única? Si no, expliqué la cardinalidad (`estado_minuto` y `objetivos_equipo` tienen granos distintos).
- [ ] Toda tasa tiene su denominador explícito y su población declarada.
- [ ] La suma de control coincide con la tabla base o con las tablas agregadas previas del autor (o la diferencia está en `docs/decisiones.md`).
- [ ] Las salidas que se publican llevan `n` y ninguna celda tiene `n` < 10.

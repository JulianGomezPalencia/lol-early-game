# Muestra sintética

**Estos datos son sintéticos (`fuente = sintetico`).** No son partidas reales y ninguna cifra de aquí dice nada sobre partidas reales de League of Legends.

- Se generan con `python src/generar_muestra_sintetica.py` (solo biblioteca estándar, semilla 42, salida idéntica en cada corrida).
- El proceso es un juguete arbitrario y documentado en el script: una fuerza latente por partida, una caminata aleatoria de diferencias por minuto y una probabilidad de victoria logística. No se leyeron los datos privados ni se ajustó a los resultados del repositorio original.
- Tiene el mismo esquema que `docs/diccionario.md`: 500 partidas; solo una parte tiene `estado_minuto` (como en los datos reales, donde solo algunas partidas tienen línea de tiempo).
- Sirve para ejecutar y depurar tus consultas SQL. Los resultados reales salen de `data/private/lol.duckdb`.

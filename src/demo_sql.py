"""Run public DuckDB queries on synthetic matches and historical calibration bins."""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = {
    'partidas': 'id_partida BIGINT, fecha DATE, parche VARCHAR, duracion_s INTEGER, '
                'gana_azul BOOLEAN, fuente VARCHAR, origen_timeline VARCHAR',
    'estado_minuto': 'id_partida BIGINT, minuto INTEGER, dif_oro INTEGER, dif_xp INTEGER, '
                     'dif_subditos INTEGER, dif_asesinatos INTEGER',
    'objetivos_equipo': 'id_partida BIGINT, lado VARCHAR, objetivo VARCHAR, primero BOOLEAN, cantidad INTEGER',
    'calibracion_15_original': 'intervalo_inferior DOUBLE, intervalo_superior DOUBLE, n INTEGER, '
                               'probabilidad_media DOUBLE, fraccion_observada DOUBLE, brier DOUBLE, '
                               'intercepto DOUBLE, pendiente DOUBLE, convergencia BOOLEAN',
}


def run():
    with duckdb.connect() as db:
        for table, schema in SCHEMAS.items():
            directory = 'derived' if table == 'calibracion_15_original' else 'sample'
            db.execute(f'CREATE TABLE {table} ({schema})')
            db.execute(f'INSERT INTO {table} SELECT * FROM read_csv(?, header=true, all_varchar=true)',
                       [str(ROOT / 'data' / directory / f'{table}.csv')])
        results = {}
        for prefix in ('00', '01', '03', '04', '05', '06'):
            path, = (ROOT / 'sql').glob(f'{prefix}_*.sql')
            selects = []
            for statement in db.extract_statements(path.read_text(encoding='utf-8')):
                result = db.execute(statement)
                if statement.type == duckdb.StatementType.SELECT:
                    selects.append(result.fetchall())
            results[prefix] = selects
        counts = dict(results['01'][0])
        assert counts['partidas'] == db.execute('SELECT count(DISTINCT id_partida) FROM partidas').fetchone()[0]
        frames = db.execute('SELECT count(*) FROM estado_minuto WHERE dif_oro <> 0').fetchone()[0]
        assert frames > 0 and db.execute('SELECT count(*) FROM lider_oro').fetchone()[0] == frames
        for minute, con_frame, ties, *_ in results['04'][-1]:
            n, = db.execute('SELECT count(*) FROM lider_oro WHERE minuto = ?', [minute]).fetchone()
            assert n == con_frame - ties
        leaders = {minute: (n, wins) for minute, n, wins, *_ in results['03'][-1]}
        comebacks = results['04'][0]
        assert comebacks
        for minute, n, wins_trailing, *_ in comebacks:
            assert leaders[minute] == (n, n - wins_trailing)
        sides = results['05'][2]
        assert len(sides) == 2 and all(row[1] == counts['partidas'] for row in sides)
        assert sum(row[2] for row in sides) == counts['partidas']
        calibration, = results['06'][-1]
        assert calibration[:2] == (412, 0.0696)
        print(f"SQL 00, 01, 03, 04, 05: synthetic sample, {int(counts['partidas'])} matches; joins and denominators checked.")
        print('SQL 06: earlier model, 412 historical test cases, ECE 0.0696.')


if __name__ == '__main__':
    run()

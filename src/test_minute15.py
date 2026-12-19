import csv
import math
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from minute15 import DATA, bands, lookup
from verificar_privacidad import PROHIBIDAS_EXACTAS, PROHIBIDAS_PREFIJO, RE_MATCH, RE_PUUID


class Minute15Test(unittest.TestCase):
    def test_counts_and_intervals(self):
        rows = bands()
        self.assertEqual(sum(int(r['n']) for r in rows), 11720)
        with (DATA / 'cobertura_minuto.csv').open(newline='') as f:
            coverage = {int(r['minuto']): int(r['n']) for r in csv.DictReader(f)}
        self.assertEqual(coverage[15], 11721)
        self.assertEqual(sum(int(r['victorias_lider']) for r in rows[3:]), 4336)
        self.assertEqual(sum(int(r['n']) for r in rows[3:]), 5007)
        for delta, expected_n in zip((1, 1000, 2000, 3000, 5000), (2536, 2243, 1934, 2707, 2300)):
            start, stop, n, wins, low, high = lookup(delta)
            self.assertEqual(n, expected_n)
            if stop:
                self.assertEqual(lookup(stop - 1)[2], n)
            p, z = wins / n, 1.96
            center = (p + z*z/(2*n)) / (1 + z*z/n)
            margin = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n)
            self.assertAlmostEqual(low, center - margin, places=4)
            self.assertAlmostEqual(high, center + margin, places=4)
            self.assertEqual(lookup(-delta), (start, stop, n, n-wins, 1-high, 1-low))

    def test_public_workbook_and_sample(self):
        root = DATA.parent.parent
        workbook = root / 'tableau/lol_early_game.xlsx'
        with ZipFile(workbook) as archive:
            sheets = [name for name in archive.namelist() if
                      name.startswith('xl/worksheets/sheet') and name.endswith('.xml')]
            self.assertTrue(sheets)
            for name in [*sheets, *[n for n in archive.namelist() if n == 'xl/sharedStrings.xml']]:
                for element in ET.fromstring(archive.read(name)).iter():
                    if element.tag.rsplit('}', 1)[-1] != 't' or not element.text:
                        continue
                    value = element.text.strip()
                    column = value.lower()
                    self.assertNotIn(column, PROHIBIDAS_EXACTAS | {'id_partida'})
                    self.assertFalse(column.startswith(PROHIBIDAS_PREFIJO))
                    self.assertIsNone(RE_MATCH.search(value))
                    self.assertIsNone(RE_PUUID.fullmatch(value))
        with (root / 'data/sample/partidas.csv').open(newline='', encoding='utf-8') as source:
            sample = list(csv.DictReader(source))
        self.assertTrue(sample)
        self.assertEqual({row['fuente'] for row in sample}, {'sintetico'})

    def test_memo_distinguishes_live_and_retrospective_signals(self):
        memo = (DATA.parent.parent / 'reports/memo.md').read_text(encoding='utf-8')
        context, findings = memo.split('## Findings', 1)
        self.assertIn('retrospective', context)
        recommendation = findings.split('## Recommended action', 1)[1].split('## KPI', 1)[0]
        self.assertIn('timestamped timeline gold', recommendation)
        self.assertIn('retrospective', recommendation)
        spanish = memo.split('## Resumen (ES)', 1)[1]
        self.assertIn('retrospectivas', spanish)
        self.assertIn('en vivo', spanish)

    def test_invalid_cli(self):
        self.assert_cli()
        with tempfile.TemporaryDirectory() as directory:
            self.assert_cli(cwd=directory)

    def assert_cli(self, cwd=None):
        script = DATA.parent.parent / 'src/minute15.py'
        for arg in ('0', 'nan', '1.5'):
            result = subprocess.run([sys.executable, str(script), arg], capture_output=True, cwd=cwd)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b'error:', result.stderr)
        result = subprocess.check_output([sys.executable, str(script), '-2400'], text=True, cwd=cwd)
        self.assertIn('29.0% (561/1,934)', result)


if __name__ == '__main__':
    unittest.main()

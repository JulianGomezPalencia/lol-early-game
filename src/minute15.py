"""Look up historical win rates for your team's minute-15 gold difference."""
import argparse
import csv
from math import sqrt
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data' / 'derived'


def bands():
    with (DATA / 'oro_ventaja_victoria.csv').open(newline='', encoding='utf-8') as source:
        return [row for row in csv.DictReader(source) if row['minuto'] == '15']


def wilson(wins, n):
    p, z = wins / n, 1.96
    scale = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / scale
    margin = z * sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / scale
    return max(0, center - margin), min(1, center + margin)


def broadcast_bands():
    rows = bands()
    for start, stop in ((0, 1000), (1000, 3000), (3000, None)):
        group = [r for r in rows if int(r['ventaja_desde']) >= start
                 and (stop is None or int(r['ventaja_desde']) < stop)]
        n = sum(int(r['n']) for r in group)
        wins = sum(int(r['victorias_lider']) for r in group)
        low, high = wilson(wins, n)
        yield dict(ventaja_desde=start, ventaja_hasta=stop, n=n, victorias_lider=wins,
                   wilson_bajo=low, wilson_alto=high)


def lookup(delta, *, broadcast=False):
    if type(delta) is not int or delta == 0:
        raise ValueError('Enter a nonzero whole number of gold. Tied games are outside these bands.')
    for row in (broadcast_bands() if broadcast else bands()):
        start = int(row['ventaja_desde'])
        stop = int(row['ventaja_hasta']) if row['ventaja_hasta'] else None
        if abs(delta) >= start and (stop is None or abs(delta) < stop):
            break
    else:
        raise ValueError('No matching published band.')
    n = int(row['n'])
    wins = int(row['victorias_lider'])
    low, high = float(row['wilson_bajo']), float(row['wilson_alto'])
    if delta < 0:
        wins, low, high = n - wins, 1 - high, 1 - low
    return start, stop, n, wins, low, high


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('gold_difference', type=int, help='your team gold minus opponent gold')
    parser.add_argument('--broadcast', action='store_true', help='use three broadcast bands')
    args = parser.parse_args()
    try:
        start, stop, n, wins, low, high = lookup(args.gold_difference, broadcast=args.broadcast)
    except ValueError as error:
        parser.error(str(error))
    label = f'{max(start, 1):,}–{stop - 1:,}' if stop is not None else f'{start:,}+'
    perspective = 'leading' if args.gold_difference > 0 else 'trailing'
    print(f'Your team is {perspective} by {label} gold at 15:00.')
    print(f'Historical win rate: {wins/n:.1%} ({wins:,}/{n:,}); 95% Wilson interval: {low:.1%}–{high:.1%}.')
    print('LAN Solo/Duo history; pooled across sides. Patch shifts and repeated players limit transfer.')


if __name__ == '__main__':
    main()

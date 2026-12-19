"""Look up historical win rates for your team's minute-15 gold difference."""
import argparse
import csv
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data' / 'derived'


def bands():
    with (DATA / 'oro_ventaja_victoria.csv').open(newline='', encoding='utf-8') as source:
        return [row for row in csv.DictReader(source) if row['minuto'] == '15']


def lookup(delta):
    if type(delta) is not int or delta == 0:
        raise ValueError('Enter a nonzero whole number of gold. Tied games are outside these bands.')
    for row in bands():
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
    args = parser.parse_args()
    try:
        start, stop, n, wins, low, high = lookup(args.gold_difference)
    except ValueError as error:
        parser.error(str(error))
    label = f'{max(start, 1):,}–{stop - 1:,}' if stop is not None else f'{start:,}+'
    perspective = 'leading' if args.gold_difference > 0 else 'trailing'
    print(f'Your team is {perspective} by {label} gold at 15:00.')
    print(f'Historical win rate: {wins/n:.1%} ({wins:,}/{n:,}); 95% Wilson interval: {low:.1%}–{high:.1%}.')
    print('LAN Solo/Duo history; pooled across sides. Patch shifts and repeated players limit transfer.')


if __name__ == '__main__':
    main()

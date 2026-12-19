# How much does a minute-15 gold lead matter?

For a LAN Solo/Duo broadcast, show historical minute-15 win rates with their sample sizes.

| Leader’s gold advantage | Wins / matches | Historical win rate | 95% Wilson interval |
|---|---:|---:|---:|
| 1–999 | 1,357 / 2,536 | 53.5% | 51.6–55.4% |
| 1,000–2,999 | 2,766 / 4,177 | 66.2% | 64.8–67.6% |
| 3,000+ | 4,336 / 5,007 | 86.6% | 85.6–87.5% |

A 1–499 lead converted 51.1% of the time (Wilson includes 50%); 500–999 converted 55.9% (53.1–58.6%). At 3,000+, 671 of 5,007 trailing teams came back (13.4%). These are pooled historical frequencies. Repeated players can make simple Wilson intervals too narrow.

![Gold lead and historical win rate by minute, with sample sizes and intervals](img/g1_ventaja_oro_victoria.png)

**Population.** 181,722 ranked matches after filtering. Of 11,911 matches with timelines, 11,721 reached a usable minute-15 frame and 11,720 had a gold leader. The lookup pools blue and red leaders. Split results by side or patch before using them for a different audience.

**Signals and timing.** Gold comes from the actual minute-15 frame. The eight-field summary score (AUC 0.794, 176,978 complete cases) is retrospective. Takedowns through 15 and farm through 10 have explicit windows. First tower metrics can reflect later events, and the end of the laning-phase window is unverified. Use timestamped features for live estimates.

**Limits.** High-ranked seed players, patch concentration, repeated players and the mix of original and random timelines limit transfer. The lookup's Wilson intervals describe binomial sampling uncertainty and can understate dependence. See the block sensitivity in the full analysis. The observed rates describe association.

## Run from a clean clone

```bash
git clone https://github.com/JulianGomezPalencia/lol-early-game.git
cd lol-early-game
bash verify.sh
python3 src/minute15.py -- -2400
python3 src/minute15.py --broadcast 1500
```

Enter **your team's gold minus the opponent's** at 15:00. The first example queries the trailing team using five detailed bands. The second uses the three broadcast bands. Verification and lookup use Python 3's standard library and the published CSVs. Use [requirements.txt](requirements.txt) for the notebook and full pipeline. With DuckDB installed, run `python3 src/demo_sql.py` to exercise the SQL on synthetic matches and reproduce the earlier model’s calibration summary from historical bins. The findings and lookup use published aggregates. The linked Tableau view uses detailed bands.

[Full analysis and reproduction](docs/analysis.md) · [Tableau dashboard](https://public.tableau.com/views/LANSolo-DuoEarlyGameHowFartoTrustaGoldLead/LANSoloDuoearlygamehowfartotrustagoldlead) · [Decision memo](reports/memo.md) · [SQL](sql/README.md) · [Notebook](notebooks/analisis.ipynb) · [Data terms](docs/datos-y-terminos.md)

Code is [MIT licensed](LICENSE). This project is independent of Riot Games.

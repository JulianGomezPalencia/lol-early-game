# How much does a minute-15 gold lead matter?

For a LAN Solo/Duo broadcast, show historical win rates in gold bands with their sample sizes. A lead under 1,000 gold converted 53.5% of the time (1,357 of 2,536). A lead of 3,000 or more converted 86.6% of the time (4,336 of 5,007).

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
```

Enter **your team's gold minus the opponent's** at 15:00. The example queries the trailing team. Verification and lookup use Python 3's standard library and the published CSVs. Use [requirements.txt](requirements.txt) for the notebook and full pipeline. The sample CSVs are synthetic. The findings and lookup use published aggregates.

[Full analysis and reproduction](docs/analysis.md) · [Tableau dashboard](https://public.tableau.com/views/LANSolo-DuoEarlyGameHowFartoTrustaGoldLead/LANSoloDuoearlygamehowfartotrustagoldlead) · [Decision memo](reports/memo.md) · [SQL](sql/README.md) · [Notebook](notebooks/analisis.ipynb) · [Data terms](docs/datos-y-terminos.md)

Code is [MIT licensed](LICENSE). This project is independent of Riot Games.

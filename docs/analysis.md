# LoL early game: how much does an early lead matter?

> **Headline.** In LAN Solo/Duo, a gold lead under 1,000 at minute 15 wins 53.5 % of the time. A lead of 3,000 or more wins 86.6 %. Eight retrospective summary signals achieve an AUC of 0.794 on 176,978 complete cases. Timing is unverified for some fields, so this is a separate retrospective comparison. First tower, herald, dragon and first kill go with winning, and they stack. All of this is association, not cause.

> Data note: the numbers in `data/sample/` are **synthetic**. They exist only so anyone can run the SQL. Every finding below comes from the private data and is published only as aggregates in `data/derived/`.

## 1. Title and audience

**Audience:** an esports team analyst, or a broadcast product team that shows a live win probability. **Decision:** which early signals to watch, and how far to trust a lead at minute 10 or 15. **Product metric:** the share of viewers who correctly interpret the displayed historical frequency (section 8).

Questions:

1. How often does the team leading in gold at minute 10 and 15 win, by size of the lead?
2. How frequent are comebacks, and up to what deficit are they seen?
3. Which early objectives (first blood, tower, dragon, herald) are associated with winning, by blue or red side? Association, not effect.
4. Can you trust a "70 %" from the model at minute 15? (calibration)
5. How well do retrospective summary signals discriminate winners in matches with and without timelines?

## 2. Executive summary

At minute 15, use timestamped timeline gold and show the historical band with its sample size and interval. Of 11,911 timeline matches, 11,721 had a usable minute-15 frame and 11,720 had a leader.

| Leader’s gold advantage | Wins / matches | Historical win rate | 95% Wilson interval |
|---|---:|---:|---:|
| 1–999 | 1,357 / 2,536 | 53.5% | 51.6–55.4% |
| 1,000–2,999 | 2,766 / 4,177 | 66.2% | 64.8–67.6% |
| 3,000+ | 4,336 / 5,007 | 86.6% | 85.6–87.5% |

A 1–499 lead converted 51.1% of the time (Wilson includes 50%); 500–999 converted 55.9% (53.1–58.6%). At 3,000+, 671 of 5,007 trailing teams came back (13.4%). These are pooled historical frequencies. Repeated players can make simple Wilson intervals too narrow.

Four measured findings (95 % intervals):

1. **Gold lead and winning (11,911 timeline matches, 40 patches).**

   | Lead at minute 15 | Win rate | n |
   |---|---|---|
   | < 1,000 | 53.5 % (CI 51.6–55.4) | 2,536 |
   | 1,000–1,999 | 62.1 % | 2,243 |
   | 2,000–2,999 | 71.0 % | 1,934 |
   | 3,000–4,999 | 81.1 % | 2,707 |
   | 5,000+ | 93.0 % | 2,300 |

   At minute 10 the same bands win 55.4 %, 66.0 %, 77.2 %, 85.1 % and 95.8 % (the 5k+ band has n = 189).

2. **Comebacks.** At minute 15 the team behind wins 27.8 % (n = 11,720). Behind by 3,000+, it wins 13.4 % (671 of 5,007). From 10,000+ behind at minute 15: 0 of 113 (CI 0–3.3 %). At minute 20 from 10,000+ behind: 8 of 625 (1.3 %).

3. **Retrospective summary signals (176,978 complete cases).** The strongest single signal is the blue-minus-red takedown difference up to minute 15 (AUC 0.753). Next are the laning-phase gold and XP advantage (0.731) and the takedowns at the first tower (0.712).
   - All eight in a cross-validated logistic model reach **AUC 0.794** (CI 0.791–0.796, day blocks). On the same 8,848 random-sample matches, minute-15 gold reaches AUC 0.8045 and the retrospective score reaches 0.7955. On the same 2,755 original-sample matches, the values are 0.8024 and 0.7912. AUC measures ranking. Feature timing, historical band frequencies and probability calibration require separate checks.
   - Observed AUC ranges are 0.788–0.797 across patches and 0.784–0.808 across months in the analyzed data.

4. **First objectives (all matches).**
   - Win rate of the team that takes it first: first tower 68.3 %, Rift Herald 65.5 %, dragon 61.6 %, first kill 56.3 %.
   - The firsts stack: blue wins 17.9 % when it takes none of the four and 80.5 % when it takes all four. This counts only the 163,835 matches where all four objectives have a first; n = 21,735 and 20,916.
   - The side baseline is 49.2 % for blue.

Also measured:
- Adding XP, minions and kills changes out-of-fold AUC by at most 0.0047 (minute 5). At minute 15, on the same 11,721 matches, AUC moves from 0.8048 to 0.8062, log loss from 0.5344 to 0.5327 and accuracy from 72.18% to 72.15%.
- The earlier minute-15 model had 412 test matches and a binned calibration error of 0.0696. Nine of ten wide bin intervals contain the mean prediction. In the 50–60% bin, the mean prediction was 55.2% and 76.3% won (n = 38). Calibration of the current model and performance on future patches remain unmeasured.

See the [broadcast memo](../reports/memo.md) for suggested wording.

## 3. View

![Win rate of the gold leader by size of lead](../img/g1_ventaja_oro_victoria.png)

![Comeback rate by size of the deficit](../img/g2_remontadas_por_desventaja.png)

![Early signals from the match summary vs timeline gold](../img/g6_senales_tempranas.png)

![First objectives and stacked firsts](../img/g4_objetivos_primero.png)

More charts: `img/g3_remontadas_por_minuto.png` and `img/g5_calibracion_min15.png`. All six come from `notebooks/analisis.ipynb`; the notebook is executed and each section prints the header of the SQL file behind it.

**Cut-off:** timeline matches run from 2024-12-24 to 2026-11-18; all matches run to 2026-11-18.

**Dashboard:** [LAN Solo/Duo early game on Tableau Public](https://public.tableau.com/views/LANSolo-DuoEarlyGameHowFartoTrustaGoldLead/LANSoloDuoearlygamehowfartotrustagoldlead). It has five views: the gold-lead and comeback heatmaps, first objectives, stacked firsts and early-signal AUC. Its data is `tableau/lol_early_game.xlsx`, built by `src/exportar_tableau.py` from `data/derived/` only. Every cell has n ≥ 10 and no match id. The Tableau view uses fine-grained bands. At minute 15, the leader and comeback views describe complementary outcomes for the same band. The console pools counts into three broadcast bands and recomputes Wilson intervals.

## 4. Data

- **Source and producer:** Riot Games API (match-v5 and timeline-v5), collected by the author (LAN Solo/Duo, queue 420).
- **Extraction:** the author collected the match files and a first set of 2,820 timelines before this case; the newest match is dated 2026-11-18. This case downloaded 9,093 more on 2026-12-03 and 2026-12-04, for a random sample of the final matches (seed 42). The download stopped at 9,093 of the 20,000 planned. Those are the first 9,093 of the seeded draw, so they are still a random sample.
- **Period and coverage:**
  - Match files: 190,432 files give **181,722 matches** after filters. They run from 2024-11-15 to 2026-11-18 over 50 patches; 97.6 % are in patches 16.16–16.22 (July to November 2026).
  - Timelines: **11,911 matches have a timeline** (2,820 original and 9,091 random), from 2024-12-24 to 2026-11-18, over 40 patches.
  - Matches with each objective: first kill 181,568, tower 179,411, dragon 180,675, herald 164,015, baron 138,749, inhibitor 160,824. Atakhan appears in 11,228 matches and Voidgrubs (`horde`) in 180,086.
- **Private vs public:** the raw matches and timelines, and the DuckDB built from them, stay private in `data/private/` (git-ignored). Riot's API terms only license displaying Game Information to app users. Redistributing it is not authorized, even anonymized. Published: SQL, code, aggregates and a synthetic sample. See `docs/datos-y-terminos.md`.
- **Synthetic sample:** `data/sample/` is **synthetic** (column `fuente = sintetico`). It has the same schema and arbitrary toy values that mean nothing about real games. See `data/sample/LEEME.md`.
- **Tables and grain:**
  - `partidas`: one row per match (181,722). The column `origen_timeline` marks whether the match has a timeline from the original sample, from the random sample, or none.
  - `objetivos_equipo`: match × side × objective (2,907,435).
  - `estado_minuto`: match × minute, only for matches with a timeline (364,585 rows). It has a different grain from `objetivos_equipo`, so joining them multiplies rows. Every query first aggregates one side to match grain.
  - `senales_tempranas`: one row per match (181,722), with the eight early signals as blue minus red. They come from the `challenges` block of match-v5.
  - `senales_control`: summary fields that look early but cover the whole match. They are kept only to show the leakage (section 6).
- **Dictionary:** `docs/diccionario.md` (types, source field, observed range, missing values).
- **Licence / terms:** Riot API output is owned by Riot; see `docs/datos-y-terminos.md`. The code and the aggregates are published; the row-level data are not.

## 5. Method

Raw JSON → **extraction** → **DuckDB** → **SQL** → **aggregates** → **notebook** → **memo**.

- `src/extraer.py` (Python) reads the match and timeline files from `LOL_DATA_DIR`. A second timeline folder is optional.
  - It filters queue 420 and duration ≥ 300 s, deduplicates, and numbers matches with a seed-42 shuffle.
  - It writes the tables above plus `exclusiones`, `conciliacion` and `verificaciones` to `data/private/lol.duckdb`.
  - Python because the inputs are nested gzip JSON.
- `src/senales.py` fits the joint early-signal model.
  - It is a logistic regression (IRLS) on the eight standardized signals.
  - Its scores are out-of-fold, with 5 folds by `id_partida % 5`.
  - `extraer.py` calls it at the end of a run.
- `src/descargar_timelines.py` downloads the random timeline sample.
  - It is resumable and respects the rate limit.
  - It needs your own Riot API key and is not needed to reproduce the analysis.
- `sql/00–07` (DuckDB): profiling, reconciliation, and one file per question. Every query declares its population, denominator and grain in its header (`sql/README.md`). DuckDB because the work is joins, aggregation and Wilson intervals (macros in `sql/00_macros.sql`) over millions of rows on a laptop.
- `src/analisis.py` runs the SQL and exports the aggregates.
  - It fits the gold logistic regression: IRLS with 5-fold cross-validation by `id_partida % 5`.
  - It controls the result against the author's earlier aggregate tables from the first collection.
- The interval CSVs identify each population and distinguish `nivel` from `diferencia`. A row for `timelines_aleatoria_menos_original` is a difference in AUC points, with the combined sample size. Use `estadistico` and the applicable `tramo` and `esquema` columns with `poblacion` as the row key.
- `src/intervalos.py` recomputes the main intervals with a block bootstrap (B = 2,000, seed 42).
  - The blocks are by day, by week and by anchor player.
  - Matches share players and days, so treating them as independent understates the uncertainty.
  - The final interval is the widest of the independent (iid) interval and the block schemes that have at least 30 blocks.
- `notebooks/analisis.ipynb` reads only `data/derived/`, draws the charts and shows each SQL header.
- **Conventions:**
  - Rates are the share of matches won; intervals are Wilson 95 % unless the text says block bootstrap.
  - Minute *k* is the timeline frame at *k* minutes; partial last frames are dropped.
  - Kills are attributed by the victim's opposing team.
  - An AUC is the chance that the signal ranks the winner above the loser; 0.5 is chance.
  - See [decisions](decisiones.md) for alternatives.

## 6. Quality

- **Reconciliation** (`docs/decisiones.md`):
  - Matches: 190,432 files → 190,431 queue 420 (−1) → 181,722 with duration ≥ 300 s (−8,709) → 181,722 with valid structure.
  - Timelines: 11,913 files (2,820 original and 9,093 random). Two random files were incomplete, which leaves 11,911, all linked to a final match.
  - No unreadable match file and no duplicate.
- **Excluded:** 1 match from another queue, 8,709 matches under 300 s, 2 incomplete timeline files, and 11,712 partial last frames (frames, not matches).
  - Early signals are left empty, not zero, when the match is shorter than the signal's window: 2,966 matches under 900 s for the 15-minute signals and 1,521 under 600 s for the 10-minute ones.
  - Every exclusion is in the `exclusiones` table.
- **Verifications:**
  - Timeline kills match the official total in 11,637 of 11,911 matches; 274 differ (2.3 %). Kills without a player killer (executions) are attributed by victim.
  - First blood from the signals matches the official first kill in all 180,971 comparable matches. First tower from the signals (`firstTurretKilled`) differs from the official first tower in 1,743 of 179,384 matches (about 1 %); the signal field is used as is.
  - 21 matches have an objective for only one team; they are kept, not filled with zeros.
  - 0 matches without a recognizable patch, and no key duplicated in any table.
- **Leakage control:** some summary fields look early but are computed over the whole match: `turretPlatesTaken`, `goldPerMinute`, `turretTakedowns` and `maxLevelLeadLaneOpponent`. Added to the eight signals, they push the AUC to 0.97–0.997, so they are kept out of the model (`senales_fuga.csv`).
- **Missing values:** none in `partidas`, `objetivos_equipo` or `estado_minuto` (see `docs/diccionario.md`). The empty early signals are counted above. `atakhan` and `voidGator` exist only in some matches and are not filled; `voidGator` never has a first.
- **Control against earlier tables** (`data/derived/conciliacion_original.csv`): 74 cells of the author's earlier comeback and objective tables, built from the first collection.
  - With the earlier tables' population (date cutoff), 62 of 74 cells are identical. The 12 that differ have two causes, both verified in the data:
    - five timelines whose partial last frame the earlier tables counted as minute 10 or 15 (−1 and −4);
    - 21 matches with Atakhan in only one team (+21).
  - On the current full set, the comeback tables are 4.2 times larger because the random timelines entered. Objectives differ by +0.80 % from new matches.
- **Representativeness of the original timelines:** the random sample gives the same minute-15 gold AUC as the 2,820 original timelines. The difference is +0.003 (CI −0.023 to 0.029), so the gold and comeback tables pool both samples.
- **Publication checks:** `python src/verificar_privacidad.py data` reports 0 problems on every CSV in `data/derived/` and `data/sample/`. It checks for id columns, cells with n < 10 and Riot identifiers.

## 7. Results

**Observed** (each linked to its query and chart):

| Claim | Evidence |
|---|---|
| Gold lead at minute 15 wins: <1k 53.5 %, 1–2k 62.1 %, 2–3k 71.0 %, 3–5k 81.1 %, 5k+ 93.0 % | `sql/03_oro.sql`, `oro_ventaja_victoria.csv`, `img/g1_ventaja_oro_victoria.png` |
| The gold leader at minute 10 wins 67.1 % overall (n = 11,808); at 15, 72.2 %; at 20, 75.9 %; at 30, 76.1 % (n = 5,957) | `oro_lider_por_minuto.csv` |
| The team behind at minute 15 wins 27.8 %; 13.4 % when behind by 3k+; 0 of 113 from 10k+ | `sql/04_remontadas.sql`, `img/g2_remontadas_por_desventaja.png`, `img/g3_remontadas_por_minuto.png` |
| Biggest overturned deficit: 6,359 gold at minute 10, 9,816 at 15, 15,258 at 20. These are extreme values, not rates. | `remontadas_maxima_desventaja.csv` |
| Single early signals, AUC: takedowns to minute 15 0.753, laning gold and XP advantage 0.731, takedowns at first tower 0.712, first tower 0.681, lane minions at 10 0.651, early gold and XP 0.637, jungle at 10 0.610, first blood 0.562 | `sql/07_senales.sql`, `senales_auc.csv`, `img/g6_senales_tempranas.png` |
| All eight together: AUC 0.794 (CI 0.791–0.796); without tower and first blood 0.784; minions and jungle alone 0.681 | `senales_auc.csv`, `intervalos_auc.csv` |
| Same matches, signals vs timeline gold at minute 15: 0.7912 vs 0.8024 (original, n = 2,755), 0.7955 vs 0.8045 (random, n = 8,848) | `senales_vs_oro_timelines.csv` |
| Blue with a lead of 20+ takedowns at minute 15 wins 86.8 % (CI 86.2–87.3); with −3 to 3, 49.1 % | `senales_tramos.csv` |
| First tower 68.3 %, herald 65.5 %, dragon 61.6 %, first kill 56.3 %, Voidgrubs 55.0 %; Baron 79.8 %, inhibitor 89.2 %, Atakhan 79.1 % (n = 535) | `sql/05_objetivos.sql`, `objetivos_primero.csv`, `img/g4_objetivos_primero.png` |
| Herald: red 67.8 % vs blue 63.6 % when each takes it first; dragon 61.1 % vs 62.2 % | `objetivos_primero.csv` |
| Blue wins 17.9 %, 31.2 %, 49.5 %, 67.5 % and 80.5 % with 0, 1, 2, 3 and 4 early firsts, on the 163,835 matches where all four objectives occurred. On all 181,722 the rates would be 17.8, 32.3, 51.2, 68.9 and 80.5 %. | `objetivos_acumulados.csv` |
| Gold-only AUC is 0.738 / 0.805 / 0.844 / 0.869 at minutes 10 / 15 / 20 / 25. Adding XP, minions and kills adds at most 0.0047 (minute 5). | `modelo_logit.csv` |
| Minute-15 calibration: 9 of 10 bins inside the interval; the 50–60 % bin observed 76.3 % (n = 38); ECE 0.070 | `sql/06_calibracion.sql`, `img/g5_calibracion_min15.png` |

**Interpretation** (not measured):
- The late-structure and Baron figures partly say who is already winning, because the team ahead is the one that reaches them.
- Team strength and game state may influence objectives, takedowns, gold and outcomes. These tables estimate associations.
- The odds ratio of gold per 1,000 falls once XP and kills enter the model: at minute 10 it goes from 1.62 to 1.40, at minute 15 from 1.46 to 1.32. Those variables are correlated with gold, so the coefficients are not separate effects.
- The similar AUCs do not establish equivalent information or availability. Some summary features can reflect first events after the cutoff, and the laning-phase measure has an unverified window.

## 8. Actions and follow-up

**Product KPI.** Measure the share of viewers who correctly interpret a displayed band as a historical win frequency in a randomized comprehension test of two display versions. Include a question about whether a strong lead can still be lost.

**Reference monitoring.** Track conversion of 3,000+ gold leads at minute 15 in new timeline cohorts. The pooled baseline is 86.6% (4,336 of 5,007); the random sample alone is 86.5% (block interval 85.0–87.8%). Review monthly when sample size is adequate. Check repeated departures alongside patch and population changes before revising the reference.

Compare the gold-only baseline with added features on held-out later patches when match-level data are available. Report out-of-fold calibration for the current model separately from the historical calibration table.

## 9. Limits

- **Sample:** the data start from high-rank LAN seed players, and 97.6 % of matches are in patches 16.16–16.22. Do not generalize to other servers or ranks.
- **Intervals and shared players:** matches share players and days, so counting them as independent understates the uncertainty.
  - Day or week blocks widen the intervals by about 10 % in the median estimate, by up to 40 % in nine of ten, and by 57 % at most; anchor-player blocks widen them by 1 % in the median and 12 % at most (`intervalos_sesgo.csv`).
  - The intervals reported for the early signals use the widest scheme, and the KPI also gives the random sample's widest interval. The Wilson intervals in the gold tables are the independent ones, so they are somewhat narrow.
- **Partial download:** 9,093 of the 20,000 planned random timelines; they are the first of the seeded draw, so they are still random.
- **Games shorter than the minute:** 100 timelines end before minute 10 and 190 before minute 15. This is separate from the 13 and 22 timelines whose partial last frame falls at minute 10 or 15 (`docs/decisiones.md` D4).
- **Survivorship:** n falls with the minute, from 11,911 timelines at minute 5 to 5,957 at minute 30. Late-minute cells describe only the matches still running.
- **Association, not cause:** nothing here shows that a lead, an objective or a takedown produces a win.
- **Calibration:** 412 matches in bins of 30–61, from the author's earlier minute-15 model, not retrained.
- **Unverified field:** The timestamp for `laningPhaseGoldExpAdvantage` is unverified. Treat the summary model as retrospective.
- **Kills:** 274 of 11,911 timelines differ from the official kill total.
- **Ties:** equal gold (3 matches at minute 10, 1 at minute 15) has no leader and is left out.

## 10. Reproduce

Requirements: Python 3.14 (tested on 3.14.3, macOS). No API key is needed to run anything below.

**(a) Synthetic sample and privacy check**

```bash
git clone https://github.com/JulianGomezPalencia/lol-early-game.git && cd lol-early-game
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python src/generar_muestra_sintetica.py
python src/verificar_privacidad.py data
```

**(b) Re-run the notebook from the published aggregates** (works from a clone; needs no private data)

```bash
python -m ipykernel install --prefix .venv --name lol-early-game
JUPYTER_PATH=.venv/share/jupyter python -m jupyter nbconvert --to notebook --execute --inplace notebooks/analisis.ipynb
```

**(c) Full reproduction** needs raw match-v5 and timeline-v5 files collected with your own Riot API key, then:

```bash
export LOL_DATA_DIR=/path/to/raw
python src/extraer.py             # builds data/private/lol.duckdb (also fits the early-signal model)
python src/analisis.py            # SQL, aggregates, model, control (add --sin-control to skip the control)
python src/intervalos.py          # block-bootstrap intervals (B = 2,000)
```

The random timeline sample needs a Riot API key: `python src/descargar_timelines.py --help`.

**End-to-end time:** path (a) about 20 s; path (b) about 3 s (plus a few seconds to register the kernel); path (c) about 1.5 min: `extraer.py` 32 s, `analisis.py` 2 s and `intervalos.py` 35–55 s (the slower figure is the first run, which reads every match file). Measured on a laptop over 190,432 match files and 11,913 timelines. Counts and charts reproduce exactly because the numbering and the bootstrap use a fixed seed (42).

## 11. Repository map and credits

```
README.md            this document
data/sample/         SYNTHETIC sample (same schema)
data/derived/        aggregates only (never row-level; every cell n >= 10)
data/private/        real row-level data (git-ignored)
sql/                 numbered queries 00-07 (see sql/README.md)
notebooks/           analisis.ipynb (executed)
src/                 extraer.py, senales.py, analisis.py, intervalos.py, descargar_timelines.py,
                     generar_muestra_sintetica.py, verificar_privacidad.py, exportar_tableau.py
docs/                decisiones.md, diccionario.md, datos-y-terminos.md
reports/memo.md      one-page memo
img/                 charts (PNG) with cut-off date
tableau/             lol_early_game.xlsx: dashboard data, built from data/derived/ only
requirements.txt
```

**Author:** Julian Gomez ([JulianGomezPalencia](https://github.com/JulianGomezPalencia)), 2026: data collection, analysis and dashboard.

**License:** the code is MIT (`LICENSE`). The match data and the aggregates built from it remain under the [Riot Games API terms](https://developer.riotgames.com/terms); the files in `data/sample/` are synthetic.

**Legal:** LoL early game case isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.

## Resumen (ES)

Con 190.432 partidas LAN de Solo/Duo (181.722 tras los filtros) y 11.911 líneas de tiempo de 40 parches, medimos cuánto pesa una ventaja temprana.

- Una ventaja de oro menor de 1.000 al minuto 15 gana el 53,5 % de las veces; una de 3.000 o más, el 86,6 %.
- Con 10.000 o más de desventaja al minuto 15 no hubo ninguna remontada (0 de 113).
- Ocho señales retrospectivas del resumen logran un AUC de 0,794 en 176.978 casos completos. Para una consulta en vivo se usa el oro del frame de minuto 15, porque algunas señales del resumen tienen una ventana incierta o posterior.
- Tomar primero torre, heraldo, dragón o primera sangre se asocia con ganar, y las señales se acumulan.

El método es extracción en Python, SQL en DuckDB con intervalos de Wilson y bootstrap por bloques, y un notebook con seis gráficos.

Límites: jugadores semilla de rango alto en LAN, partidas que comparten jugadores y días (los intervalos por bloques son hasta un 57 % más anchos), y asociación, no causa.

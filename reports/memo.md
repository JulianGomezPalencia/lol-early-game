# Memo for the esports analyst / broadcast product lead: how far to trust an early gold lead in LAN Solo/Duo

<!-- One page. Audience: esports analyst or broadcast product lead. Data cut-off: timeline matches 2024-12-24 to 2026-11-18; all matches to 2026-11-18. Every figure comes from data/derived/ and is calculated by code (src/analisis.py, src/senales.py, src/intervalos.py). -->

## Context

A broadcast that shows a live win probability has to decide how much weight an early lead deserves. So does a team analyst reading the first minutes. We used two sets of LAN Solo/Duo matches:
- 11,911 matches with a per-minute timeline, over 40 patches;
- 181,722 matches with a match summary, from Nov 2024 to Nov 2026.

We asked four questions:
- how often an early gold lead holds;
- how often the team behind comes back;
- what taking the first objective goes with;
- how well retrospective match-summary signals distinguish winners.

## Findings

1. **Minute-15 gold leads and outcomes.** Based on 11,720 matches with a leader, out of 11,721 usable minute-15 frames and 11,911 timelines.

| Leader’s gold advantage | Wins / matches | Historical win rate | 95% Wilson interval |
|---|---:|---:|---:|
| 1–999 | 1,357 / 2,536 | 53.5% | 51.6–55.4% |
| 1,000–2,999 | 2,766 / 4,177 | 66.2% | 64.8–67.6% |
| 3,000+ | 4,336 / 5,007 | 86.6% | 85.6–87.5% |

A 1–499 lead converted 51.1% of the time (Wilson includes 50%); 500–999 converted 55.9% (53.1–58.6%). At 3,000+, 671 of 5,007 trailing teams came back (13.4%). These are pooled historical frequencies. Repeated players can make simple Wilson intervals too narrow.

2. **Comebacks exist but fade fast.** At minute 15 (`sql/04_remontadas.sql`):
   - the team behind wins 27.8 % of matches (n = 11,720);
   - with a deficit of 3,000 or more it wins 13.4 % (671 of 5,007);
   - with a deficit of 5,000–7,500 it wins 8.3 % (n = 1,684);
   - from a deficit of 10,000 or more, no team won (0 of 113; the interval reaches 3.3 %).

3. **The summary score distinguishes winners retrospectively.** Eight match-summary signals achieve an AUC of 0.794 (interval 0.791–0.796) on 176,978 complete cases (`sql/07_senales.sql`).
   - The signals are takedowns to minute 15, lane minions and jungle at 10, laning-phase and early gold+XP advantage, takedowns at the first tower, first tower and first blood.
   - On the same 8,848 random-sample matches, minute-15 gold reaches AUC 0.8045 and the retrospective score reaches 0.7955. On the same 2,755 original-sample matches, the values are 0.8024 and 0.7912. AUC measures ranking. Feature timing, historical band frequencies and probability calibration require separate checks. First tower can occur after minute 15 and the laning-phase cutoff is unverified.
   - The strongest single signal is the takedown difference to minute 15 (0.753).

4. **Objectives taken first go with winning, and the signals stack** (`sql/05_objetivos.sql`).
   - Win rate of the team that takes it first: first tower 68.3 %, Rift Herald 65.5 %, dragon 61.6 %, first kill 56.3 %.
   - Blue wins 17.9 % when it takes none of the four early firsts and 80.5 % when it takes all four. This counts only the 163,835 matches where all four objectives occurred.
   - Blue wins 49.2 % of all matches, so side alone is a small effect.

Team strength and game state may influence both early leads and outcomes. Adding XP, minions and kills changes out-of-fold AUC by at most 0.0047 (minute 5). At minute 15, on the same 11,721 matches, AUC moves from 0.8048 to 0.8062, log loss from 0.5344 to 0.5327 and accuracy from 72.18% to 72.15%.

## Recommended action

At minute 15, use timestamped timeline gold and show the appropriate historical band, sample size and interval. Use “small edge” for 1–999, “about two in three” for 1,000–2,999 and “strong lead, comebacks still happen” for 3,000+. Use the eight summary signals for retrospective analysis. The console’s `--broadcast` flag uses these three bands. The linked Tableau view uses detailed bands.

## KPI to watch

**Product KPI.** Measure the share of viewers who correctly interpret a displayed band as a historical win frequency in a randomized comprehension test of two display versions. Include a question about whether a strong lead can still be lost.

**Reference monitoring.** Track conversion of 3,000+ gold leads at minute 15 in new timeline cohorts. The pooled baseline is 86.6% (4,336 of 5,007); the random sample alone is 86.5% (block interval 85.0–87.8%). Review monthly when sample size is adequate. Check repeated departures alongside patch and population changes before revising the reference.

## Limits

- Seed players come from high LAN ranks, and 97.6 % of matches are in patches 16.16–16.22 (July to November 2026).
- Matches share players and days. Blocking by day or week widens the intervals by about 10 % in the median estimate and by 57 % at most; blocking by player by 12 % at most. The early-signal intervals above use the widest scheme.
- Only 9,093 of the 20,000 planned random timelines were downloaded. They are the first of a seeded random draw, so they are still a random sample.
- Matches that are still running at minute 25 are not a random sample of all matches (survivorship). Late-minute cells describe those only.
- The earlier minute-15 model had 412 test matches and a binned calibration error of 0.0696. Nine of ten wide bin intervals contain the mean prediction. In the 50–60% bin, the mean prediction was 55.2% and 76.3% won (n = 38). Calibration of the current model and performance on future patches remain unmeasured.

## Resumen (ES)

Con 11.911 partidas LAN con línea de tiempo y 181.722 con resumen:
- Una ventaja de oro menor de 1.000 al minuto 15 gana el 53,5 % de las veces, de 1.000 a 2.999 el 66,2 % y de 3.000 o más el 86,6 % (671 remontadas).
- Desde una desventaja de 10.000 al minuto 15 no hubo remontadas (0 de 113).
- Ocho señales retrospectivas del resumen alcanzan un AUC de 0,794 en 176.978 casos completos. Algunas pueden reflejar eventos posteriores al minuto 15 o tienen una ventana incierta. Para una lectura en vivo al minuto 15, usa el oro con marca de tiempo de la línea de tiempo.
- Tomar primero torre, heraldo, dragón y primera sangre se asocia con ganar, y las señales se acumulan: 17,9 % con ninguna y 80,5 % con las cuatro.

Es asociación, no causa.

**Acción:** mostrar la ventaja por bandas con su tasa histórica, no un solo porcentaje.

**Límites:**
- jugadores semilla de rango alto;
- partidas que comparten jugadores y días, con intervalos por bloques de hasta un 57 % más anchos;
- descarga aleatoria parcial;
- calibración de 412 partidas tomada de un modelo previo del autor.

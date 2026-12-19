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

1. **A lead under 1,000 gold is close to a coin flip; a lead of 3,000 or more is rarely lost.** At minute 15 (`sql/03_oro.sql`, `data/derived/oro_ventaja_victoria.csv`):

   | Lead at minute 15 | Win rate | n |
   |---|---|---|
   | < 1,000 | 53.5 % (95 % CI 51.6–55.4) | 2,536 |
   | 3,000–5,000 | 81.1 % | 2,707 |
   | 5,000+ | 93.0 % | 2,300 |

2. **Comebacks exist but fade fast.** At minute 15 (`sql/04_remontadas.sql`):
   - the team behind wins 27.8 % of matches (n = 11,720);
   - with a deficit of 3,000 or more it wins 13.4 % (671 of 5,007);
   - with a deficit of 5,000–7,500 it wins 8.3 % (n = 1,684);
   - from a deficit of 10,000 or more, no team won (0 of 113; the interval reaches 3.3 %).

3. **The summary score distinguishes winners retrospectively.** Eight match-summary signals achieve an AUC of 0.794 (interval 0.791–0.796) on 176,978 complete cases (`sql/07_senales.sql`).
   - The signals are takedowns to minute 15, lane minions and jungle at 10, laning-phase and early gold+XP advantage, takedowns at the first tower, first tower and first blood.
   - On the same 8,848 timeline matches, the AUC is 0.805 for minute-15 gold and 0.796 for the retrospective score. First tower can occur after minute 15, and the cutoff for laning-phase gold and XP advantage is unverified.
   - The strongest single signal is the takedown difference to minute 15 (0.753).

4. **Objectives taken first go with winning, and the signals stack** (`sql/05_objetivos.sql`).
   - Win rate of the team that takes it first: first tower 68.3 %, Rift Herald 65.5 %, dragon 61.6 %, first kill 56.3 %.
   - Blue wins 17.9 % when it takes none of the four early firsts and 80.5 % when it takes all four. This counts only the 163,835 matches where all four objectives occurred.
   - Blue wins 49.2 % of all matches, so side alone is a small effect.

This is association, not cause: the team that is ahead is usually also the better team, and it is the one that takes the objectives. Adding XP, minions and kills to gold changes the out-of-fold AUC by at most 0.004 at every minute from 5 to 25. Gold alone gives 0.738 at minute 10 and 0.805 at minute 15.

## Recommended action

In a live win-probability display, show the early lead at minute 10–15 as a band, not as a single percentage. Use three bands, each with its historical rate and interval from this table: under 1k "even", 1k–3k "edge", 3k+ "strong". Do not label a lead under 1k as an advantage. For a live minute-15 read, use timestamped timeline gold. Use the eight summary signals for retrospective analysis.

## KPI to watch

**Conversion of a 3,000+ gold lead at minute 15**: matches won by the team with a lead of 3,000 or more, divided by matches still running at minute 15 with such a lead.
- **Today:** 86.6 % (4,336 of 5,007; 95 % CI 85.6–87.5).
- **Check:** the random sample alone gives 86.5 % with a block-bootstrap interval of 85.0–87.8.
- **Cadence:** recompute monthly on new timeline matches. A fall of several points outside the interval means the meta or the population changed, and the bands should be redone.

## Limits

- Seed players come from high LAN ranks, and 97.6 % of matches are in patches 16.16–16.22 (July to November 2026).
- Matches share players and days. Blocking by day or week widens the intervals by about 10 % in the median estimate and by 57 % at most; blocking by player by 12 % at most. The early-signal intervals above use the widest scheme.
- Only 9,093 of the 20,000 planned random timelines were downloaded. They are the first of a seeded random draw, so they are still a random sample.
- Matches that are still running at minute 25 are not a random sample of all matches (survivorship). Late-minute cells describe those only.
- The minute-15 calibration comes from the 412 test matches of the author's earlier model and is not retrained here. ECE is 0.070, and 9 of 10 bins fall inside the interval; the 50–60 % bin observed 76 % with n = 38.

## Resumen (ES)

Con 11.911 partidas LAN con línea de tiempo y 181.722 con resumen:
- Una ventaja de oro menor de 1.000 al minuto 15 gana solo el 53,5 % de las veces; una de 3.000 o más gana el 86,6 %.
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

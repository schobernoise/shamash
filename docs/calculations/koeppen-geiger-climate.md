---
tags:
title: Köppen-Geiger Climate
cover:
draft: true
updated: 2026-12-11T20:00:00
---
## Facts

### What it is
- The Köppen-Geiger climate class of every DEM cell, from the [[calculations/climate|climate]]'s monthly temperature and precipitation.
- Classified per DEM cell since desktop 0.4.0-rc.5; before, it was blocks of the climate grid.
- Read by the Köppen lens and legend, [[calculations/deserts|deserts]] (BWh and BWk), [[calculations/dem-erosion|erosion]] (dryness) and [[calculations/networks|networks]]; [[calculations/texture|texture]] no longer reads it.

### Inputs
- The climate's 12 monthly sea-level temperatures and monthly precipitation, on the climate grid.
- The DEM's heights (Terrain's, not the eroded one) and the lapse rate.

### How it works (orogen `climate.downscaled_classes`, `koppen.classify`)
1. The monthly temperatures and rain are interpolated bilinearly from the climate grid to each DEM cell; the temperature is lowered by the lapse rate to the cell's own height. Rain is only interpolated.
2. Rules of Kottek et al. 2006, with two generalisations for other worlds: a "month" is a twelfth of the body's year, and summer is each cell's warmest six months rather than a calendar half-year; thresholds are in Earth months and years, so precipitation comes in mm per 30 days.
3. E first: EF where the warmest month is below 0 °C, ET below 10 °C.
4. B: the dryness threshold is 2 × mean temperature + 28 when at least 2/3 of the rain falls in summer, + 0 when at most 1/3 does, else + 14; annual rain under 10× it is arid, under 5× desert (BW) rather than steppe (BS); h where the annual mean is at least 18 °C, k otherwise.
5. A where the coldest month is at least 18 °C: Af with every month at least 60 mm, Am by the monsoon criterion, As with a dry summer month, else Aw.
6. C where the coldest month is above −3 °C, else D; s for a dry summer, w for a dry winter, f otherwise; a (warmest ≥ 22 °C), b (four months ≥ 10 °C), d (D with coldest ≤ −38 °C), else c.
7. Numbered and coloured as Beck et al. 2018, so a map compares with theirs code for code; As, missing from their legend, is code 31 in a colour of shamash's own.
8. Short English names after Kottek et al. 2006 and Peel et al. 2007.

### Output
- `koppen.asc` on the DEM's grid, `koppen.json` (classes, colours, descriptions) and `koppen.png`.

### Numbers
- Earth at 1° against Beck et al. 2018: 57.8 % of land by area in the right main class; on ETOPO heights (0.2°) 56.6 % before the classes moved to DEM cells and 56.8 % after.
- Shares of land by main class on a test world at 0.1°, before → after the move to DEM cells: A 13 → 15 %, B 27 → 27 %, C 18 → 21 %, D 15 → 15 %, E 19 → 21 %; before, 8 % of the 0.1° land lay in climate cells counted as sea and had no class.
- Cost: 2.7 s at 0.1°; `koppen.asc` is 32 MB at 0.1°, `koppen.png` 190 kB.
- The vectorised classifier agreed with the earlier per-cell version on 20 000 random cells across 30 classes.

### Limits
- Rain shadows are as coarse as the climate grid, since rain is not downscaled.
- Scores against Earth are compared on the climate grid (area-weighted majority, a cell counting when at least half its area is classified), and quoted by area, not per cell: per cell over-weights the poles.
- The classes inherit the climate's errors: no Indian monsoon of the right length, Arctic summers too cold (EF where Beck has ET and Dfc).
- On one test world the land at the south pole has warmer summers than the band at 70–80° S, so the pole is classed D.

### Where the facts come from
- `orogen/CLAUDE.md`: *Köppen per DEM cell*, *The climate model*, *Surface wetness*, *Sea ice*, `koppen.py`, `climate.py`; `orogen/src/orogen/koppen.py`.
- `docs/development/definitions/layers/climate.md`.

Settings and sources: [[development/definitions/layers/climate|Climate settings]].

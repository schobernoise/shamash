---
tags:
title: Deserts
cover: "[[calculation-deserts.webp]]"
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---

![[calculation-deserts.webp]]
- Finds where sand seas (ergs) lie and which dunes their winds build, as a guide for drawing.
- Changes nothing in the DEM: real dunes are smaller than an 11 km cell.
- Runs per [[snapshots|snapshot]] after [[calculation-climate|climate]].

### Inputs
- The DEM (eroded when [[calculation-dem-erosion|erosion]] ran).
- The [[calculation-koeppen-geiger-climate|Köppen-Geiger classes]] per DEM cell.
- The climate's two solstice wind files.
- Setting: `area`.

### Algorithmic Steps ([[shamash-orogen]] `deserts.build`)
1. Arid land: cells of class BWh or BWk.
2. Sand collects in basins: an erg is arid land whose slope, smoothed, is under `ERG_SLOPE` and whose local mean height lies below the regional mean height.
3. A majority filter and a minimum area (`MIN_ERG_KM2`) clean the mask into coherent ergs.
4. Wind regime: drift potential proportional to U³ per wind vector (Fryberger & Dean 1979, no threshold velocity); RDP/DP above 0.8 is transverse, from 0.3 linear, below star (the commonly quoted cut-offs, not checked against the paper).
5. Crest trend: the direction that maximises the gross bedform-normal transport (Rubin & Hunter 1987); crests drawn every `CREST_SPACING`, star dunes as small crosses.
6. With an `area`, computed everywhere and replaced only inside it; ergs outside are kept from the earlier run.

### Output
- `ergs.geojson` (erg number, dune type, crest azimuth, RDP/DP, area in km²), `crests.geojson` and `deserts.json`.

### Numbers
- On Earth (ETOPO heights, the model's climate): 26 ergs; right across the southern Sahara and Sahel, the Rub' al Khali, the Thar, the Kalahari, the Great Sandy and the Tanami.
- The slope and basin tests pass 24.5 % of Earth's arid (BW) land and 37 % of a test world's, measured while the tests were designed; real sand seas cover about a fifth to a quarter of deserts (an often quoted figure, not checked).
- With Köppen per DEM cell, a test world went from 24 to 20 ergs and arid land from 7.3 to 6.2 M km².
- Timing: 0.9 s on a test world, 0.6 s on Earth at 0.1°.

### Limits
- Every erg comes out transverse with RDP/DP 1.00: the model's circulation gives each place one wind direction all year, so linear and star dunes need winds that vary within a cell (topographic steering, a thermal low). The classifier itself is tested on synthetic winds.
- Where the climate is wrong the ergs are: the central Saharan sand seas are missing (too wet there), false ergs sit in Bolivia's lowlands, the Gran Chaco, Manitoba, Minnesota, on the Volga and in Bangladesh; the Taklamakan is missing.

Settings in [[settings-deserts|Deserts settings]]

> [!info] Sources
> - [Fryberger & Dean (1979), *Dune forms and wind regime*](https://pubs.usgs.gov/pp/1052/report.pdf)
> - [Rubin & Hunter (1987)](https://doi.org/10.1126/science.237.4812.276)

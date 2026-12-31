---
tags:
title: Hydrology
cover: "[[calculation-hydrology.webp]]"
draft: false
updated: 2026-12-31T12:00:00
ai-written: true
---

![[calculation-hydrology.webp]]
- Finds where rain goes on the ground: rivers, lakes, closed basins, salt flats.
- Reads the elevation and the climate; leaves the elevation unchanged (carving valleys is [[calculation-dem-erosion|erosion]]).
- Runs per [[snapshots|snapshot]], after [[calculation-climate|climate]] (and erosion, when it is on).

### Inputs
- Elevation of every cell from [[calculation-terrain|terrain]], or from erosion when it ran.
- Rain and temperature through the year from climate.

### Algorithmic Steps ([[shamash-orogen]] `hydrology.build`, five modules, one algorithm each)
1. Depressions: Priority-Flood (Barnes et al.) fills every pit just enough that water can leave it; only cells below the lowest pass on their way to the sea are visited, found over the graph of the basins and the passes between them (Cordonnier et al. 2019).
2. Drainage: D8, every cell drains to its lowest neighbour; neighbours wrap in longitude and cross each pole; flow is summed level by level upstream to downstream.
3. Runoff: potential evaporation from temperature (Thornthwaite); evaporation and runoff split by the Budyko curve in Fu's form.
4. Lakes: a single-level Fill-Spill-Merge water balance: a lake fills until it spills into the next basin or until evaporation from its surface balances the inflow; a lake that never spills is terminal; dry terminal basins become salt flats.
5. Rivers: drawn where the summed discharge passes `river_discharge` (default 50 m³/s, range 10–5000), ordered by Strahler number, written as lines.

### Output
- Rivers (lines, with discharge and Strahler order), lakes and salt flats (areas), and the water mask (`water.png`) linked into the Inkscape map.

### Numbers
- Every land cell drains to a strictly lower neighbour, and all land area arrives at the sea or a closed basin exactly.
- A test world (ea) at 0.1°: runoff ratio 0.42 (Earth's land about 0.35–0.4), lakes 1.9 % of land (Earth about 2 %), 106 terminal lakes, 18 salt flats; 7.8 s.
- Earth's real relief (ETOPO 2022 at 0.1°): the Amazon, Orinoco, Paraná, Nile, Niger and Zambezi reach the right coasts; Victoria, Tanganyika, Malawi, the Sudd, Chad and the Altiplano appear where they are; 14.6 s.

### Limits
- Flat ground drains in straight parallel lines (an effect of the filling); shamash's own terrains are rough enough that it shows only on smooth coastal plains.
- A gorge narrower than one cell is averaged away, so the basin behind it fills: on Earth at 0.1° the Congo basin becomes one lake.
- Evaporation is held at its value for 26.5 °C above that temperature; the largest modelled river on Earth carries 43 000 m³/s against the Amazon's 209 000.


Settings in [[settings-hydrology|Hydrology settings]]

> [!info] Sources
> - [Lehman & Mulla (2014)](https://doi.org/10.1016/j.cageo.2013.04.024)
> - [Cordonnier, Bovy & Braun (2019), *A versatile, linear complexity algorithm for flow routing in topographies with depressions*](https://doi.org/10.5194/esurf-7-549-2019)
> - [Mark (1984)](https://doi.org/10.1016/S0734-189X(84)80011-0)
> - [Fairfield & Leymarie (1991)](https://doi.org/10.1029/90WR02658)
> - [Barnes, Callaghan & Wickert (2021)](https://doi.org/10.5194/esurf-9-105-2021)
> - [Strahler (1957)](https://doi.org/10.1029/TR038i006p00913)
> - Fu (1981), *Scientia Atmospherica Sinica 5, 23-31*
> - [Zhang et al. (2004)](https://doi.org/10.1029/2003WR002710)

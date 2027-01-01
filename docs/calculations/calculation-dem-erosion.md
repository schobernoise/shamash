---
tags:
title: Erosion
cover: "[[calculation-terrain.webp]]"
draft: false
updated: 2026-12-31T12:00:00
ai-written: true
---

![[calculation-terrain.webp]]

- Carves the DEM by rivers and glaciers and deposits the eroded sediment downstream, on a copy of [[calculation-terrain|terrain]]'s DEM.
- Each run starts again from the terrain's DEM, so runs do not stack.
- Off (duration 0) unless set; new projects are written with 2.0 Myr.
- Stays off on an imported DEM.
- Runs per [[snapshots|snapshot]] after [[calculation-climate|climate]]; [[calculation-hydrology|hydrology]] and later layers read the eroded DEM when it exists.

### Inputs
- Terrain's DEM and its volcano cones.
- The climate: runoff, the warmest month (for ice) and the Köppen classes per DEM cell (for dryness).
- Settings: `duration`, `erodibility`, `deposition`, `glacial`, `steps`, `area`.

### Algorithmic Steps ([[shamash-orogen]] `erosion.build`)
1. One law: Yuan et al. 2019's erosion and deposition law (after Davy & Lague 2009), dh/dt = −K (pA)^m S + G Qs / (pA), with m 0.5 and n 1; the discretisation is shamash's own.
2. Solved implicitly receiver-first as Braun & Willett 2013, with the sediment flux from the previous of three Gauss-Seidel passes; the cell's own sediment is implicit too.
3. Glaciers: Hergarten 2021's glacial erosion, the same law on the ice flux, ice made where the warmest month is below freezing at the cell's height; meltwater erodes the rest. `glacial` multiplies the erodibility for ice.
4. Routing: Priority-Flood every step, Rho8 receivers (Fairfield & Leymarie 1991) so channels branch, and linear hillslope diffusion at 25 m²/yr as a sub-grid proxy.
5. Mass is guarded: deposition is capped at what arrives, stream power may only lower a cell, lakes take only positive sediment; sea level is the base level and land stays above `LOWEST_LAND`.
6. Dry basins keep their depth: dryness from the climate's Köppen classes (1 for BWh and BWk, 0.5 for BSh and BSk) or the orographic rain shadow; a lake takes sediment only up to 150 m × dryness below its spill level, and a dry basin's outlet passes on less water.
7. Where no water flows, as on a planet without rain, rivers cut nothing and only the slopes are smoothed.
8. Volcanoes stay young: the cones are taken off before eroding and added back after.
9. With an `area`, each step's change is weighted from 0 outside to 1 at 50 km inside the edge; drainage stays global.

### Output
- The eroded `dem.png`, `dem_8bit.png`, `relief.png`, `dem.json`, `change.png` (the change in metres), its picture `change_map.png` and `erosion.json` with the mass balance.

### Numbers
- Calibrated on a test world at 0.1° over 2 Myr in 10 steps: lowering above 1500 m median 31, p90 180, p99 736 m; the deepest valley 3.5 km; 22.5 % of land glaciated; 73 s.
- On Earth's real relief (ETOPO, same parameters) the change is small: median 2, p90 60, p99 402 m above 1500 m; 19 % of land raised over 10 m as basins fill; 110 s.
- Mass balance: eroded = deposited + exported to the sea + overflowed from full lakes, to 0.06 % on a test world.
- 3, 5 and 10 Gauss-Seidel passes give the same landscape (mountain lowering p90 184 / 176 / 170 m); 3 are used.
- Erosion lowered small volcano peaks by a median 564 m in 2 Myr before the cones were kept young.

### Limits
- `FLUVIAL_ERODIBILITY` (1e-7 /yr) is calibrated for 0.1° cells only, since slopes are cell-averaged.
- Implicit steps are stable at any length but not step-independent: 0.5 Myr in 2 steps carved 1.4 km.
- Sediment reaching the sea is lost; marine deposition and coastline change are not modelled.
- On Earth 43 % of land comes out glaciated, the climate's Arctic being too cold.
- Parallel gullies remain on long planar slopes.
- Where incision is strong, a 50 km area taper still reads as an edge.
- Yuan et al. 2019's full text was not read; the law is assembled from the abstract and citing papers.


Settings in [[settings-erosion|Erosion settings]]

> [!info] Sources
> - [Yuan et al. (2019)](https://doi.org/10.1029/2018JF004867)
> - [Davy & Lague (2009)](https://doi.org/10.1029/2008JF001146)
> - [Braun & Willett (2013)](https://doi.org/10.1016/j.geomorph.2012.10.008)
> - [Hergarten (2021)](https://doi.org/10.5194/esurf-9-937-2021)
> 

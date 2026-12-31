---
tags:
title: Terrain
cover: "[[calculation-terrain.webp]]"
draft: false
updated: 2026-12-31T12:00:00
ai-written: true
---

![[calculation-terrain.webp]]
- Builds one global DEM of a [[snapshots|snapshot]]'s present from the plates, their boundaries and the crust that rode on them.
- Runs after [[calculation-tectonics|tectonics]]; [[calculation-climate|climate]], [[calculation-hydrology|hydrology]], [[calculation-networks|networks]] and [[calculation-dem-erosion|erosion]] read its DEM.
- Refuses a snapshot without `next/crust.npz` (built before desktop 0.4.0-rc.3): Tectonics has to run again.
- A DEM imported with Map Import, or the Earth template's ETOPO DEM, is kept; Terrain skips it unless run with `--overwrite`, which keeps the old files as `.bak`.

### Inputs
- The snapshot's plates at 0 Ma, the plates' Euler-pole rotations, and the crust grids (ocean age, thickness, crust 20 Myr before the present).
- The continents: the reconstructed ones at 0 Ma (`continents` 0) or the body's own drawing in `continents.gpkg` (`continents` 1); with a drawing only the land changes, the boundaries stay the reconstruction's.
- The convection potential of generated plates (`convection.asc`), for the uplands; drawn plates have none.
- The body's gravity, from its mass and radius.

### Algorithmic Steps ([[shamash-orogen]] `dem.build`)
1. Boundaries: every 0.5° along the plate boundaries, the two plates' velocities from their Euler poles (v = ω × r) and the crust on each side name the kind: collision, subduction, island arc, rift, ridge, transform; kind and shortening are smoothed along each line (`boundaries.smoothed`).
2. Coast: the reconstructed coast is warped by two fractal noise fields (6 octaves, frequency 8), scaled by the Tectonics resolution; the crust's ages, thickness, shelf width, uplift and depressions are moved with it. Drawn continents are not warped.
3. Base: continental lowland rising inland from the coast (`COAST_HEIGHT`, e-folding `INTERIOR_SCALE`); a shelf 31 km wide on active margins and 88 km on passive ones (Harris et al. 2014's means), then a slope down to the age-depth floor; plain Perlin noise (Perlin 2002) on the sphere, `ROUGHNESS` 150 m standard deviation.
4. Sea floor: depth from the crust's age by GDH1 (Stein & Stein 1992): 2600 + 365 √t m below 20 Myr, 5651 − 2473 e^(−0.0278 t) m after.
5. Roots: land lifted where the crust was thicker than 35 km 20 Myr before the present, by Airy isostasy, 0.15 m per m of root; no coast rise on crust from 50 to 60 km thick, so a plateau stands on its root alone.
6. Uplands and sags: dynamic topography from half the convection potential and half noise, up to 3000 m (after Glišović & Forte 2019); sags down to 500 m over downwellings (after Crosby, Fishwick & White 2010), never taking land below `COAST_HEIGHT`.
7. Uplift: collisions, subductions and arcs give an uplift rate after Cortial et al. 2019 (u0 f(d) g(v), g the closing rate over 100 mm/yr, capped at 1), asymmetric about a peak after Cordonnier et al. 2018 (collision 2.0e-3 m/yr, subduction 1.3e-3, arc 2.5e-4); folds of 60 km wavelength (at least 4 cells) and along-strike segments; arcs broken into islands by noise; low interior ranges on thick crust (heuristic).
8. Growth: 20 Myr in 1 Myr implicit steps of the stream power law (Cordonnier et al. 2016's k 5.61e-7 /yr, m 0.5, n 1), solved receiver-first after Braun & Willett 2013 with Priority-Flood and Rho8 receivers, against the uplift and the crust's thickening of those 20 Myr. Land is never cut below its base; while a cell has a root, 85 % of the cut rock rises back.
9. Plateaus: the regional uplift fades as the ground nears a plateau height of 0.6–1 × 5000 m (scaled by Earth's gravity over the body's), after Braun & Yamato 2010; 0.6 of the fold relief stays on a plateau.
10. Rain in the growth: every 5 Myr, the climb moist air needs from the sea (Dijkstra on a ~1° grid) gives a wetness, 0.05 + 0.95 e^(−climb/3000 m), after Roe 2005; dry ground fills its closed basins towards 150 m × dryness below the spill level and is smoothed, except on thick crust.
11. Cuts: trenches, rifts and transforms cut in, blurred over 50 km twice; arc volcanoes (180 km behind a subduction, 150 km behind an arc, after England, Engdahl & Thatcher 2004) and 40 hotspots (after Morgan 1971) added as cones.
12. Uplift, depressions and detail scale with Earth's gravity over the body's; the result is clipped to the map's elevation range.

### Output
- `dem.png` (16-bit), `dem_8bit.png` (rounded away from sea level, for Inkscape), `relief.png` (hypsometric colours, 15 stops, hillshaded at azimuth 315°), `dem.json`, and `volcanoes.png` (the cones, so erosion can leave them young).

### Numbers
- Earth's DEM takes about 5 s at 1° and 3.5 min at 0.1° (settings page); 0.05° has four times the cells of 0.1°.
- On two test worlds at 0.1° Terrain takes 140 and 212 s.
- Heights scale with resolution as res^−0.24 (p99 of land); the erodibility is scaled by (0.5° / res)^0.25 so p99 stays 2942–2976 m from 1° to 0.1°.
- Share of land above 3, 5 and 7 km on a test world at 1°: 3.2 %, 0.57 %, 0.14 %; Earth's ETOPO sample (without Antarctica): 3.1 %, 0.52 %, 0.
- Land in height bands 0–0.2 / 0.2–0.5 / 0.5–1 / 1–2 / 2–3 / 3–5 / above 5 km on a test world at 0.1° with the dry plateaus (eroded DEM, 60° S – 60° N): 29.2 / 32.0 / 16.9 / 13.0 / 3.0 / 5.1 / 0.7 %; Earth 27.5 / 30.5 / 20.4 / 15.3 / 2.9 / 2.9 / 0.6 %.
- Warping the coast changes 6 % of cells at 0.1° and keeps the land share (29.3 % on a test world).
- Closed basins after sags and the dry-basin rules, on a test world at 0.1°: 5.3 % of arid land, against Earth's 9.7 %.

### Limits
- Too much ground stands above 3 km (5.8 % of land on a test world against Earth's 3.5 %), because dry ground erodes less; the largest area above 2 km is 2.20 M km² against Earth's 3.89.
- Interior ranges on plateaus come out round and worm-like where Tibet's run long and east–west; local relief above 3 km is 373 m on a test world against Earth's 224 m.
- Arid land is 24.7 % of land against Earth's 34 % (a climate question).
- Plate outlines keep the 0.5–1° staircase of the plate grid away from the warped coast; straight seams can show on the sea floor where the nearest trench sample switches lines.
- 16 cells of 6.5 M reached the 9200 m clip at 0.1° in the strongest collision of one test world.
- Volcano cones are added after the growth; Earth's small isolated peaks (mostly volcanoes) are otherwise missing.


Settings in [[settings-terrain|Terrain settings]].

> [!info] Sources and Further Reading
> #### Sources
> - [Harris, Macmillan-Lawler, Rupp & Baker (2014)](https://doi.org/10.1016/j.margeo.2014.01.011)
> - [Stein & Stein (1992)](https://doi.org/10.1038/359123a0)
> - [Perlin (2002)](https://doi.org/10.1145/566654.566636)
> - [Cortial, Peytavie, Galin & Guérin (2019), *Procedural tectonic planets*](https://doi.org/10.1111/cgf.13614)
> - [Cordonnier et al. (2016), *Large scale terrain generation from tectonic uplift and fluvial erosion*](https://doi.org/10.1111/cgf.12820)
> - [Cordonnier, Cani, Benes, Braun & Galin (2018), *Sculpting mountains: interactive terrain modeling based on subsurface geology*](https://doi.org/10.1109/TVCG.2017.2689022)
> - [Cordonnier, Bovy & Braun (2019), *A versatile, linear complexity algorithm for flow routing in topographies with depressions*](https://doi.org/10.5194/esurf-7-549-2019)
> - [Braun & Yamato (2010), *Structural evolution of a three-dimensional, finite-width crustal wedge*](https://doi.org/10.1016/j.tecto.2009.08.032)
> - [Glišović & Forte (2019), *Two deep-mantle sources for Paleocene doming and volcanism in the North Atlantic*](https://doi.org/10.1073/pnas.1816188116)
> - [Crosby, Fishwick & White (2010), *Structure and evolution of the intracratonic Congo Basin*](https://doi.org/10.1029/2009GC003014)
> - [England, Engdahl & Thatcher (2004), *Systematic variation in the depths of slabs beneath arc volcanoes*](https://doi.org/10.1111/j.1365-246x.2003.02132.x)
> - [Morgan (1971), *Convection plumes in the lower mantle*](https://doi.org/10.1038/230042a0)
> - [Roe (2005), *Orographic precipitation*](https://doi.org/10.1146/annurev.earth.33.092203.122541)
> - [Fielding, Isacks, Barazangi & Duncan (1994), *How flat is Tibet?*](https://doi.org/10.1130/0091-7613(1994)022%3C0163:HFIT%3E2.3.CO;2)
> - [Braun & Willett (2013)](https://doi.org/10.1016/j.geomorph.2012.10.008)



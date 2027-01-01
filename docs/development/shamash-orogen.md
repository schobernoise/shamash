---
tags:
title: shamash-orogen
cover:
draft: false
updated: 2027-01-02T00:30:00
ai-written: true
---
> shamash-orogen is an experimental python package and cli-tool for heuristic DEM-generation and tectonic movement.
## Architecture

What each of [shamash-orogen](https://codeberg.org/schobernoise/shamash/src/branch/main/orogen)'s verbs does. shamash-core runs them in-process; they can also be run on their own.

One verb each, all `python -m orogen VERB PHASE OUT [--resolution DEG] [--crs WKTFILE]`
but `reconstruct`, which writes into the phase:

- **`reconstruct`**: the plates drawn at `duration` Ma turned rigidly about
  their Euler poles at a constant rate to 0 Ma (Rodrigues' rotation, Cox &
  Hart 1986), cut at the antimeridian and closed through a pole a plate comes
  to cover; continents split along the plates and carried by them; slivers of
  imperfect snapping resolved; the overlap and gap reported. Writes
  `reconstructed/{plates,continents}_<t>Ma.geojson` every `step` Myr and
  `next/`, the present made to tile the globe again (overlaps to the plate
  with more continent, gaps shared along mid-ocean ridges). ea's 19 plates,
  21 snapshots: 4 s. Then the crust (after Cortial et al. 2019): samples
  spaced at the Tectonics resolution ride on their plates in 2 Myr steps.
  Where one comes to lie on another plate, ocean goes down under continent and
  older ocean under younger; continent against continent is a collision, and
  the crust that goes under is added to the thickness of the crust it ran into
  (up to 70 km, the rest shared out over the same plate's continent). Ground
  no plate covers becomes new ocean that rides away with the plate beside it.
  Thick crust thins back towards 35 km with an e-folding time of 50 Myr. The
  crust at the end goes on with the next snapshot (`next/crust.npz`, read
  from `seed/` there). Writes `crust/crust.asc` (1 continent, 0 ocean),
  `ocean_age_myr.asc`, `thickness_km.asc` and `orogeny_age_myr.asc` (Myr
  since the last collision). rc403's earth at 1°: 40 s, at 0.5°: 3 min.
- **`seafloor`**: seafloor age and depth at the present, the ages from the
  crust `reconstruct` moved (ocean of the first snapshot starts 60 Myr old).
  Depth from age by GDH1 (Stein & Stein 1992). Writes `seafloor_age.asc`,
  `seafloor_depth.asc`.
- **`history`**: where the action was. On a fixed grid, the Myr each cell lay
  under two or more plates (convergence) and under none (divergence) over the
  phase. Writes `overlap_myr.asc`, `gap_myr.asc`.
- **`boundaries`**: the present plate boundaries every 0.5°, classified from
  the two plates' Euler-pole velocities and the crust on each side:
  collision, subduction, island arc, rift, ridge, transform; with the
  shortening each has seen (closing rate × duration). Writes
  `boundaries.geojson`.
- **`orogeny`**: what the boundaries do to the ground. Collisions, subductions
  and island arcs lift it at a rate (after Cortial et al. 2019): faster the
  faster the plates close, on both sides of a collision, a cordillera inland of
  a subduction, a chain of islands offshore of an arc. Trenches, rift valleys
  and transforms are cut directly. Writes `uplift_mm_yr.asc` and
  `depression.asc`.
- **`dem`**: everything composed, on the present continents with their coast
  warped by fractal noise up to the Tectonics resolution (continents drawn
  with `--continents` stay as drawn): continental lowlands rising inland, shelf
  and slope down to the age-depth ocean floor, and fractal noise on the sphere;
  land lifted where the crust was thicker than 35 km 20 Myr ago (Airy
  isostasy, 0.15 m per m); then ranges grown for 20 Myr by the stream power
  law (Cordonnier et al. 2016) against the boundaries' uplift and the crust's
  thickening in those 20 Myr, so they get crests, spurs and valleys, where
  eroding thick crust lowers the ground by only 15% of the rock cut away (the
  root rises), and closed basins are left as they are, so lakes can form in
  them; then the trenches and rifts cut in; uplift and depressions
  scaled by Earth's gravity over `--gravity`, clipped to `--range`.
  Writes `dem.png` (16-bit, `--range` spans black to white), `dem_8bit.png`
  (the same rounded away from sea level, for a drawing program to reproduce
  exactly), `relief.png` (the heights in a hypsometric colour ramp with a
  hillshade, what the app shows as height; the erosion verb writes one too)
  and `dem.json`, and with `--asc` the float grid `dem.asc`. rc341's earth at 0.1°: 5.5 minutes, 3 of them growing the ranges.

- **`climate`** (`orogen climate DEM_PNG OUT --planet planet.json --range LOW
  HIGH [--set KEY=VALUE]`): a body's climate from its heights and the parameters shamash-core
  writes to `climate/planet.json`. A seasonal energy balance model on the
  lon/lat grid (outgoing radiation linearised about the body's own
  equilibrium with a sea, by the exact T⁴ law without one, moist and anisotropic heat transport, ice that brightens the
  albedo while its global mean stays the body's Bond albedo), Hadley cells
  from Held & Hou scaled to Earth's 30 deg, an ITCZ that follows the warmest
  air, rain at the ITCZ and along storm tracks, carried upwind over land by a
  semi-Lagrangian sweep, and the sea's heat carried by wind-driven gyres
  (`ocean.py`, the Stommel model: western boundary currents, coastal
  upwelling). With `subsolar` in planet.json (a planet that always shows its star the same face) there is a day side and a night side: wind and rain go to the point under the star instead of Hadley cells and an ITCZ, and heat spreads equally in both directions. Writes monthly-derived temperatures, precipitation,
  Köppen-Geiger classes (`koppen.py`, Kottek et al. 2006, coloured as Beck et
  al. 2018) per DEM cell, from the monthly fields interpolated to it and the
  temperature lowered to the cell's own height, solstice winds, ocean currents, the twelve months
  (`monthly.npz`) and `climate.json`. Six values
  are a choice about the world rather than physics and can be set per run
  with `--set` (`itcz_reach`, `dry_damping`, `rainfall`, `humidity`,
  `inland_scale`, `mixed_layer`); shamash-core carries them in map.yml and
  shamash-gui puts them on its climate page, and `climate.json` records
  what a run used. Earth at 1 deg: 20 s, 61.7% of land by area in
  the right main class.

`--crs` takes the body's geographic CRS as WKT (shamash-core's
`qgis/project.json` holds it) and writes it beside each grid as a `.prj`.

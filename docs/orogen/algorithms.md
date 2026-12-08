# shamash-orogen: the algorithms

What each of [shamash-orogen](../../orogen)'s verbs does. shamash-core runs them in-process; they can also be run on their own.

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
  21 snapshots: 4 s.
- **`seafloor`**: seafloor age and depth at the present. Within each plate's
  half of an opened ocean, age runs from 0 at the ridge to the phase's duration
  at the plate's edge; ocean floor older than the phase is assumed `duration +
  --initial-age` (60 Myr). Depth from age by GDH1 (Stein & Stein 1992).
  Writes `seafloor_age.asc`, `seafloor_depth.asc`.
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
- **`dem`**: everything composed: continental lowlands rising inland, shelf
  and slope down to the age-depth ocean floor, and fractal noise on the sphere,
  then ranges grown for 20 Myr against the boundaries' uplift by the stream
  power law (Cordonnier et al. 2016), so they get crests, spurs and valleys,
  and the trenches and rifts cut in; uplift and depressions scaled by Earth's
  gravity over `--gravity`, clipped to `--range`.
  Writes `dem.png` (16-bit, `--range` spans black to white), `dem_8bit.png`
  (the same rounded away from sea level, for a drawing program to reproduce
  exactly) and `dem.json`,
  and with `--asc` the float grid `dem.asc`. rc341's earth at 0.1°: 5.5 minutes, 3 of them growing the ranges.

- **`climate`** (`orogen climate DEM_PNG OUT --planet planet.json --range LOW
  HIGH [--set KEY=VALUE]`): a body's climate from its heights and the parameters shamash-core
  writes to `climate/planet.json`. A seasonal energy balance model on the
  lon/lat grid (outgoing radiation linearised about the body's own
  equilibrium, moist and anisotropic heat transport, ice that brightens the
  albedo while its global mean stays the body's Bond albedo), Hadley cells
  from Held & Hou scaled to Earth's 30 deg, an ITCZ that follows the warmest
  air, rain at the ITCZ and along storm tracks, carried upwind over land by a
  semi-Lagrangian sweep, and the sea's heat carried by wind-driven gyres
  (`ocean.py`, the Stommel model: western boundary currents, coastal
  upwelling). Writes monthly-derived temperatures, precipitation,
  Köppen-Geiger classes (`koppen.py`, Kottek et al. 2006, coloured as Beck et
  al. 2018), solstice winds, ocean currents and `climate.json`. Six values
  are a choice about the world rather than physics and can be set per run
  with `--set` (`itcz_reach`, `dry_damping`, `rainfall`, `humidity`,
  `inland_scale`, `mixed_layer`); shamash-core carries them in map.yml and
  shamash-gui puts them on its climate page, and `climate.json` records
  what a run used. Earth at 1 deg: 20 s, 57.4% of land by area and 67.2%
  of cells in the right main class.

`--crs` takes the body's geographic CRS as WKT (shamash-core's
`qgis/project.json` holds it) and writes it beside each grid as a `.prj`.

# CLAUDE.md

shamash-orogen: algorithms that turn a plate-tectonic history into terrain,
started 2026-10-15 as stage 2 of shamash-core's `feature/tectonics` branch (its
CLAUDE.md has the tectonics conventions this builds on). Meant to grow into a
collection of such algorithms.

## Structure

- **One module per algorithm** (`seafloor.py`, `history.py`, ...), each with one
  CLI verb in `cli.py`'s `VERBS` map. A new algorithm is a module plus a verb.
- **Two shared modules only**: `grid.py` (the lon/lat grid: cell centres,
  `rasterise` via shapely's vectorised `contains_xy`, ESRI ASCII output) and
  `phase.py` (reading a shamash-core phase directory). Nothing else is shared;
  don't add a utils module. Algorithm modules may use each other
  (`reconstruction` uses `rotation`, `tiling` and `ridges`; `tiling.parts` and
  `surface_fraction` are used throughout).
- **numpy and shapely, nothing else.** No GDAL, QGIS or pygplates. shamash-core
  depends on it and imports it: `orogen.reconstruction.build` from
  `map tectonics`, `orogen.dem.build` from `map terrain`. Installed editable
  into shamash-core's venv.
- **No comments and no docstrings** (since 2026-10-16, as in shamash-core): a
  source is cited as a comment above the function that uses it; everything
  the docstrings and `#:` notes said is under *Details by module* below, the
  place for new notes too. Help text (argparse) is not a comment.
- No test suite: verify by running against a real phase and looking at the
  grids in QGIS (or rendered offscreen with PyQGIS, `/usr/bin/python3` on Arch).

## Input

A phase directory as shamash-core writes it: `gplates/tectonics.json` (duration,
step, polar limit, every plate's pole and angle), `gplates/{plates,continents}.geojson`
(the drawing, densified to 1°; `reconstruct` reads these), `reconstructed/{plates,continents}_<t>Ma.geojson` (valid lon/lat
polygons within ±180, already wrapped), `next/plates.geojson` (the present with
gaps shared along ridges). Plates are keyed by `PLATEID1`.

## What the first run (ea, phase 1, 19 plates, 200 Myr) established

- **Timing**: seafloor 0.7 s at 0.5°, 2.9 s at 0.1°; history 2.9 s at 0.5°, 70 s
  at 0.1° (19 plates × 21 snapshots rasterised). History stays coarse; only the
  final composition runs at 0.1°.
- **Overlay results can be GeometryCollections** (polygons plus stray edge
  lines), whose `.boundary` is `None`; `seafloor.polygonal()` keeps the
  polygons.
- **Known limits**: distances are planar lon/lat, so ridges near a pole fan out
  in a star; ridges in a gap cut by the antimeridian are found per side; ocean
  floor older than the phase is one flat age.
- **Steps 3–5 (boundaries, orogeny, dem), and what the renders taught**:
  - Kinds of boundary must not *add*: a collision on a cordillera on an arc
    stacked to 13.8 km. Uplift takes the highest kind, depressions the
    deepest; each kind is its own nearest-sample field.
  - Raw per-sample classification flickers: the kind near a threshold
    (dashed trenches), the shortening between neighbours (straight steps in
    the plateaus), and an arc's overriding side when the seafloor ages on
    both sides are close (trench drawn as bars across the line).
    `boundaries.smoothed` takes the window majority kind, the majority side,
    and the mean shortening along each line merged with `line_merge`;
    `orogeny.blurred` (50 km, twice, wrapping at ±180) removes the seams where
    the nearest sample jumps to another line.
  - Perlin fbm spreads only ~0.15 and ridged noise centres at ~0.64:
    `noise.on_sphere` standardises both, so `ROUGHNESS` is metres of
    standard deviation. Negative lattice coordinates must go float → int64 →
    uint64; float → uint64 directly is undefined.
  - Coast distance with an unlimited reach made the nearest-point search
    scan every point: 17 s of 23 at 0.5°. `COAST_REACH` 2500 km gave
    byte-identical output in 6 s.
  - **Offscreen PyQGIS renders: keep references to the layers.**
    `QgsMapSettings` holds them weakly, and layers built inline came out
    blank whenever the garbage collector ran first. Pseudocolour shaders
    also need explicit classification min/max.
- **ESRI ASCII is for the spike**: 50 MB at 0.1°. The DEM goes out as a 16-bit
  PNG with georeferencing, shamash-core's height-channel format.

## The reconstruction (2026-10-16), replacing pygplates

`reconstruction.py` is `build_tectonics.py`'s flow moved here from shamash-core
(`tiling.py` and `ridges.py` are its sliver, report and next-phase halves,
unchanged); `rotation.py` is new and replaces pygplates. What running it on ea
established:

- **Cut, turn, follow, close, join.** Pieces of 30° (`CELL`) are far smaller
  than a hemisphere, so each turned ring winds around a pole 0 or ±360°; one
  that winds is closed through the pole on its inside, which its orientation in
  the drawing plane gives (rotations keep it). A point-in-polygon test for the
  pole was the first attempt and failed exactly when the pole lay on a ring.
- **`NUDGE`**: an edge turned within its own great circle's plane passes
  exactly over a pole, where longitude is undefined. An arrow along a meridian
  does it to every meridian edge, the CELL cuts included: shamash-core's
  fixture hit it at once. Every rotation is composed with 1e-6° about a generic
  axis; edges passing close by are split (`WIDEST_STEP` 2°) until followed.
- **`WIDEST_STEP` 2°, not 90°**: near a pole a straight lon/lat segment between
  turned vertices is far from the great circle; a box turned over the pole lost
  0.47% of its area at 90°.
- **`JOIN_GRID`**: joined exactly, neighbouring pieces left cracks (their
  shared vertices differ in the last bits): 64 holes in ea's 0 Ma plates, and
  `boundaries` classified a crack as a 4700 km collision across a plate. Snap
  rounding on 1e-9° closes them; `tiling.parts` fills holes under `SLIVER`.
  What stays is the 0.01° polar-limit hole, carried with its plate.
- **Against pygplates on ea**: overlap = gap at 0 Ma (24.26%; pygplates
  24.26/24.33), plate areas conserved to 0.0014% over 200 Myr (pygplates
  lost up to 0.095%, at the antimeridian), per-snapshot symmetric difference
  ≤ 0.165%, all of it ground pygplates dropped. 4 s against 3.4 s.
- **The DEM is sensitive to that difference**: 1% of cells moved by more than
  500 m, though the boundaries matched to 99.9% within 0.5°. 1.3% of samples
  changed kind at a threshold and 1.7% flipped their overriding side, and a
  flipped side moves a trench and its arc by 100–300 km. A robustness gap in
  `boundaries.smoothed`, not a reconstruction error.
- `ridges.ridged` rounds its seeds to 6 decimals, not 9: seeds 1e-9° apart
  made GEOS build self-intersecting Voronoi cells.

## The climate model (2026-10-16)

`climate.py` replaced ExoPlaSim for shamash (gfortran, Linux, ~7.5 min per ea
orbit, no CH4 in its radiation; ea froze at every CO2 share). What
calibrating it on Earth established (sample Earth heights, the seed world's
parameters, against Beck et al. 2018's 0.5 deg map regridded to 1 deg by
majority; the scratch scripts are not kept):

- **Outgoing radiation must be linear, not e sigma T^4.** The blackbody slope
  (3.35 W/m2/K for Earth) is too stiff: seasons and the equator-to-pole
  gradient came out far too small. Linearised about the body's own
  equilibrium T0 with `WATER_VAPOUR_FEEDBACK` 0.62 (North et al.'s 2.09) on
  ocean worlds, the global sea-level mean is T0 exactly, i.e. the body's own
  `surface_temperature`.
- **Transport is moist and anisotropic.** Plain diffusion gives the P2
  profile: 7 C at 40 deg against Earth's 13. Diffusing moist static energy
  (Hwang & Frierson 2010) multiplies D by up to 3.5 in the tropics; it is
  refactored once per orbit from the last orbit's temperatures. Isotropic
  mixing smoothed land-sea contrast over sqrt(D/B) ~ 3000 km, so Yakutsk
  swung 22 K a year (real 58): `ZONAL_SHARE` 0.1. Land heat capacity hardly
  mattered.
- **Winds turn with Coriolis per hemisphere** (u = sign(lat) sign(v)), so
  trades crossing a displaced ITCZ become westerly, as a monsoon's do.
- **The score is not the target.** Lower D kept raising the Köppen agreement
  (71% at D 0.1) while the tropics reached 33 C and 80 N -48 C; D 0.2 keeps
  the zonal means near Earth's (27 C at the equator, 23 at 20 deg) at 65%.
- **Calibrated constants**: `EARTH_DIFFUSION` 0.2, `ZONAL_SHARE` 0.1,
  `EARTH_GRADIENT` 0.203 (what gives Earth 30 deg Hadley cells), `P0` 3.7
  (1003 mm a year), `ITCZ_REACH` 0.65 (at 0.8 the ITCZ sat on the Sahara's
  heat low), `STORM_WIDTH` 0.4 (wider wets the subtropics, narrower dries
  the mid-latitudes: B against C).
- **Known errors on Earth**: west coasts too cold (London 2 C, real 11: no
  advection of ocean warmth), no Indian monsoon (Mumbai 170 mm, real 2400),
  Arctic land summers too cold (EF where Beck has ET and Dfc), Amazon and
  Congo half as wet as they are. By reference class: A 52%, B 49%, C 49%,
  D 30%, E 99%.
- `koppen.classify` is vectorised; on 20 000 random cells it agreed with the
  spike's per-cell version everywhere, across 30 classes.
- **Timing**: Earth 10 s at 1 deg, 21 orbits to settle; ea 7.5 s, 13 orbits.

## Ocean currents (2026-10-16, `ocean.py`)

The diffusion-only model was cold on west coasts (London 2 C, real 11). Two
fixes were tried; what running them on Earth established:

- **Advecting the air's heat with the wind does not help, and is gone.**
  With the full surface wind, mid-latitudes and London overshot (19 C) and
  the poles froze: the overturning cells carry energy poleward *aloft*,
  against their surface flow, so surface-wind advection moves it the wrong
  way. With the zonal wind alone it only smeared continents along their
  latitude, like more zonal diffusion: the score fell to 59-64%, D from 30%
  to as low as 2%. London stayed cold either way because the model's North
  Atlantic itself was ~0 C: the sea had to carry the heat first.
- **Stommel gyres do.** psi from r lap(psi) + beta dpsi/dx = curl(tau)/rho by
  red-black SOR (it diverged at omega 1.9, converges at 1.6; the beta term
  makes the system non-symmetric), psi = 0 on land except islands under
  `ISLAND_CELLS`. The mixed layer is advected along transport / `GYRE_DEPTH`
  (150 m), semi-Lagrangian with a coast-aware interpolation and a global
  energy fixer (`conserved`); Ekman upwelling relaxes coastal cells towards
  the polar sea at `UPWELLING_RATE` 0.1 (at 1.0 Lima froze to 2 C, and the
  fixer handed the cold to the tropics).
- **On Earth**: gyres of 21 Sv, the fastest current 0.79 m/s; every boundary
  current runs the right way (Gulf Stream and Kuroshio NE, Brazil and East
  Australian S, Canary and California S, Humboldt and Benguela N, the North
  Atlantic Drift E), western ones 4-7 times faster than eastern. London
  6/13/0 C, Cfc (was 2/9/-4, ET); Brisbane and Shanghai Cfa; Lima stays a
  desert (BWk). The main-class score is unchanged within noise (63.8%
  against 64.6%): the larger errors (monsoon, Arctic summers) are elsewhere.
- **Cost**: Earth 23 s at 1 deg (25 orbits), ea 13 s. Precomputing the
  bilinear weights per orbit (`interpolator`) and the island labels per run
  took it from 34 s.
- The 5-deg current arrows are drawn with square-root lengths around the
  median speed, or the gyre interiors (a few cm/s) vanish beside the
  boundary currents.

## Details by module

Recovered from the comments and docstrings stripped on 2026-10-16, verbatim: what each module does, what each constant means (with its unit), what each function returns. Sources are cited as comments where they are used. Add a new note under the module it is about.

### `boundaries.py`

The present plate boundaries of a phase, sampled and classified.

Boundaries are where the plates of next/ meet -- the present with overlaps resolved and new seafloor shared along ridges, so the plates tile the globe. Every SPACING degrees along each, the two plates' velocities come from their Euler poles (v = omega x r, the phase's constant rotations): the part across the boundary says whether they close or open, the part along it marks a transform. The crust a few hundred km to each side then names the kind:

```
closing   continent | continent  -> collision
          ocean | continent      -> subduction, the ocean going under
          ocean | ocean          -> island arc, the older floor going under
opening   continent on either side -> rift; ocean only -> ridge
sliding   -> transform
```

Since the rotations are constant, a boundary point has closed at the same rate all phase long: shortening = closing rate x duration (mm/yr x Myr = km).

Constants:

- `SPACING`: Degrees between boundary samples.
- `SIDE`: Degrees to each side of a boundary at which its crust is looked up.
- `STILL`: mm/yr below which a boundary is not moving at all.
- `DOMINANT`: A boundary closes or opens when that part of the motion is at least this share of the sliding part; otherwise it is a transform.
- `KIND_WINDOW`: Samples to each side over which a boundary's kind, and its shortening, are smoothed along it. Near a threshold the kind flickered from sample to sample (dashed trenches), and shortening jumping between neighbours cut straight steps into the ranges.

Functions:

- `angular_velocities()`: {plate_id: omega, rad/Myr as an xyz vector}.
- `local_velocity()`: (east, north) velocity in km/Myr, i.e. mm/yr, of a point on a plate.
- `classify()`: Every boundary sample of the phase's present. age_at(lon, lat) gives the seafloor age there, to tell which ocean floor is older.
- `smoothed()`: The samples of one boundary line, in order, each taking the commonest kind among its neighbours (with the overriding side of the nearest neighbour of that kind), the side most of its neighbours' normals point to, and the mean shortening around it. Near-equal seafloor ages on both sides of an arc flipped its side from sample to sample, drawing the trench as bars across the boundary.
- `along()`: (point, unit tangent in east/north) every SPACING degrees of a line.
- `sample()`: (lon, lat, normal from a into b, closing and sliding mm/yr).
- `offset()`: The point `degrees` of arc away along an (east, north) direction.
- `describe()`: Name the boundary and turn its normal towards the overriding side (for a collision, a ridge or a transform the side does not matter).
- `write()`: The samples as GeoJSON points, to look at in QGIS.

### `climate.py`

A body's climate from its heights and planetary parameters: monthly temperature, precipitation and surface winds, and from them Köppen-Geiger classes (koppen.py). A worldbuilding model, fast enough to rerun after every change of the map, not a GCM.

```
temperature    a seasonal energy balance model on the lon/lat grid:
               C dT/dt = Q (1 - albedo) - e sigma T^4 + div(D grad T),
               after Budyko 1969 and Sellers 1969 in the two-dimensional,
               seasonal form of North, Cahalan & Coakley 1981,
               https://doi.org/10.1029/RG019i001p00091. e is the body's
               effective emissivity (shamash's greenhouse_effect), so the
               global mean follows the same balance as the body's own
               surface temperature; ice and snow brighten the albedo but
               its global mean is held at the body's Bond albedo.
circulation    the Hadley cell's width from Held & Hou 1980,
               https://doi.org/10.1175/1520-0469(1980)037%3C0515:NASCIA%3E2.0.CO;2,
               anchored to Earth's 30 deg; cells alternate thermally
               direct and indirect to the pole, and follow the ITCZ, the
               warmest latitude of each month and longitude.
ocean          the mixed layer carried by wind-driven gyres and cooled
               where coastal upwelling brings deep water up (ocean.py).
precipitation  wet at the ITCZ and along the storm tracks of the
               thermally indirect cells, dry where the air descends, more in warm air
               (Clausius-Clapeyron), less the further the air has come
               over land and the more it has climbed (a semi-Lagrangian
               sweep upwind), more on windward slopes.
```

Every coefficient marked heuristic is a guess calibrated on Earth.

Constants:

- `EARTH_PRESSURE`: Earth, the anchor of every scaling here.
- `EARTH_DIFFUSION`: W/m2/K, the heat transport of Earth's atmosphere and ocean as diffusion of dry static energy on the unit sphere (moist transport multiplies it), calibrated on Earth's zonal mean temperatures (heuristic).
- `LATENT_HEAT`: Moist transport (Hwang & Frierson 2010, https://doi.org/10.1029/2010GL045440): diffusing moist static energy c_p T + L q rather than c_p T multiplies D by 1 + (L / c_p) RH dq_s/dT, with q at this relative humidity over a body with an ocean. Zonal mixing is weaker than meridional by ZONAL_SHARE, or continents could not keep seasons of their own (heuristic).
- `EARTH_GRADIENT`: Earth's equator-to-pole difference of the model's sea-level temperature over its global mean, the Held & Hou scaling's reference: what gives Earth its 30 deg.
- `WATER_VAPOUR_FEEDBACK`: Outgoing radiation is linearised about the body's equilibrium temperature T0, e sigma T0^4 + B (T - T0), as in Budyko's A + B T, so the global mean is the body's own: B is the blackbody slope 4 e sigma T0^3 times this share on a body with an ocean, where warmer air holds more water vapour, a greenhouse gas (Earth: 0.62 x 3.35 = North et al.'s 2.09 W/m2/K).
- `MIXED_LAYER`: m and J/m2/K, an ocean mixed layer of 50 m; and the share of the air column's heat capacity that takes part in the seasonal cycle over land (heuristic; Siberia's seasons hardly depend on it).
- `ICE_ALBEDO`: Albedo of ice and snow, and the temperatures (deg C) over which ground and sea go from open to frozen (heuristic).
- `LAPSE_SHARE`: The environmental lapse rate as a share of the dry adiabat g / c_p: Earth's 6.5 K/km of 9.8.
- `CONVERGED`: The spin-up ends when no cell's orbit mean moves more than this (K).
- `ITCZ_REACH`: How far the ITCZ may stray from the equator, as a share of the Hadley cell, and the width (deg of longitude) it is smoothed over.
- `SURFACE_WIND`: Surface winds: speed at the middle of a cell (m/s) and the angle they cross the isobars at, towards low pressure (heuristic).
- `P0`: Precipitation, mm per Earth day: P0 times the belt, moisture and inland factors (heuristic, P0 calibrated on Earth's ~1000 mm a year).
- `INLAND_SCALE`: km over which air loses its moisture over land, its loss per km climbed, and the extra rain per unit of windward slope (heuristic).
- `GYRE_DEPTH`: The mixed layer is carried by the wind-driven currents (ocean.py): their transport spread over a wind-driven layer GYRE_DEPTH deep (heuristic). Where the wind drives the surface water offshore, water from below wells up at UPWELLING_RATE times the Ekman transport per mixed layer (heuristic), at the temperature of the sea poleward of DEEP_WATER_LATITUDE, where deep water forms. Departure points are traced in substeps of at most ADVECTION_STEP_CELLS grid cells.
- `ARROW_SPACING`: Wind arrows written every this many degrees.

Functions:

- `build()`: The climate of a body written into out; returns the summary. heights is any whole-globe lon/lat array of metres (rows north first); planet is the mapping shamash-core writes to climate/planet.json.
- `regrid()`: (land share, mean height of the land part) of each grid cell, from a finer whole-globe array, every fine cell weighted by its area.
- `spin_up()`: The energy balance model run orbit after orbit to a repeating year: {"months": (12, rows, cols) sea-level temperature in K, "open_albedo", "orbits", "converged"}. cooling is the lapse-rate drop to the ground (K) that decides where it is frozen.
- `departure()`: (lon, lat) each cell centre's air or water was at dt seconds ago, traced backwards along a velocity field (2, rows, cols), (east, north) in m/s, in substeps of at most ADVECTION_STEP_CELLS cells.
- `drifted()`: t with `share` of each sea cell replaced by the sea's value at its departure point (semi-Lagrangian advection, `at_departure` an interpolator; land is left out of the interpolation, and a cell whose departure point is mostly land keeps its own), then fixed to the heat content it had (`conserved`).
- `upwelled()`: t relaxed by `fraction` (per step) towards the deep water's temperature where water wells up, the heat it takes spread back over the globe, as the upwelled water warms again elsewhere (`conserved`).
- `conserved()`: moved shifted uniformly so its weighted heat content is before's: neither semi-Lagrangian advection nor upwelling conserves it alone (a global fixer).
- `frozen()`: Share of each cell under ice or snow, from its temperature in K.
- `diffusion()`: Two implicit solvers, across latitude and along longitude, for (inertia - div(D grad)) T = rhs: each a tridiagonal system per column or row, factored once per orbit (Thomas algorithm), the longitudinal one cyclic (Sherman-Morrison). D scales Earth's transport by pressure, heat capacity, molar mass and rotation as in Williams & Kasting 1997, https://doi.org/10.1006/icar.1997.5759, and grows with the moisture warm air carries (`moist`), at the temperature (K) of the last orbit.
- `moist()`: 1 + (L / c_p) RH dq_s/dT of each cell, from the saturation vapour pressure by the Magnus formula (Alduchov & Eskridge 1996, https://doi.org/10.1175/1520-0450(1996)035%3C0601:IMFAOS%3E2.0.CO;2); 1 on a body without an ocean.
- `factored()`: A solver for tridiagonal systems along axis 0, one per column: the Thomas algorithm's forward sweep done once, its substitution per call.
- `cyclic()`: factored() for cyclic systems (row 0 and n-1 coupled, as longitude wraps), by Sherman-Morrison: one ordinary solve plus a correction.
- `circulate()`: Surface winds (12, 2, rows, cols), (east, north) in m/s, and {"hadley": deg, "edges": each cell's poleward edge in the coordinate stretched from the ITCZ (0) to the pole (90), "itcz": (12, cols), "storms": per month (latitudes (1, cols), width in deg) of the storm tracks, the middle of each thermally indirect cell}.
- `convergence_line()`: (12, cols): the ITCZ, the temperature-weighted mean latitude of the warmest air within ITCZ_REACH of the Hadley cell, after smoothing the temperature over ITCZ_SMOOTHING of longitude.
- `precipitation()`: (12, rows, cols) mm per Earth day.
- `carried()`: (humidity 0..1, windward slope) of each cell: air is saturated over the sea and loses moisture with every km it travels over land and every km it climbs, traced upwind by a semi-Lagrangian sweep.
- `interpolator()`: sample() at fixed lon/lat points, its indices and weights worked out once: a function of the field alone.
- `sample()`: Bilinear values of a whole-globe grid at lon/lat points, wrapping in longitude.
- `arrows()`: Arrows of a velocity field (2, rows, cols) every ARROW_SPACING degrees, as GeoJSON lines from each point a third of the spacing per `typical` m/s downstream, or, compressed, with the square root of that length and at most 0.9 of the spacing, so slow flow stays visible beside fast; still points are left out.

### `cli.py`

`orogen VERB PHASE OUT`: one verb per algorithm, each reading a shamash-core tectonics phase directory and writing ESRI ASCII grids into OUT; `orogen reconstruct PHASE` writes the phase's own snapshots instead, so takes no OUT, and `orogen climate DEM OUT --planet planet.json` reads a dem.png instead.

### `dem.py`

One global DEM of a phase's present, composed from the other algorithms:

```
base     continents rise from lowlands at the coast to an interior
         plateau; the sea floor falls from the coast over a shelf and a
         slope to its age-depth (seafloor.py)
relief   the boundaries' mountains, trenches and rifts (orogeny.py)
detail   fractal noise on the sphere (noise.py): gentle everywhere,
         ridged and stronger where the boundaries raised the ground
```

Relief and detail scale with Earth's gravity over the body's: the same crust stands higher where it weighs less. That is a first-order guess, not isostasy; the base and the sea floor are left as on Earth. The result is clipped to the elevation range the map project uses.

Constants:

- `COAST_HEIGHT`: m: continental lowland at the coast, and the interior it rises to.
- `INTERIOR_SCALE`: km over which the land rises (e-folding).
- `SHELF_DEPTH`: m and km: the shelf break, and the slope from it down to the ocean floor.
- `COAST_REACH`: km beyond which the coast no longer shapes the ground: the rise inland has e-folded five times over, shelf and slope end at 300 km.
- `ROUGHNESS`: Standard deviation of the detail: m everywhere, and as a share of the relief the boundaries raised, in ridged noise.

Functions:

- `coast_distance()`: km from each cell to the nearest coast, points every 0.1 deg along it; infinite beyond COAST_REACH.
- `rings()`: Every exterior and interior ring of a (multi)polygon.
- `build()`: compose() written into out: dem.png (16-bit, `elevation` (low, high) spanning black to white), dem_8bit.png, dem.json and, with asc, the float grid dem.asc. Returns the heights.

### `grid.py`

A whole-globe grid in longitude and latitude, the one thing every algorithm here shares: cell centres, polygons rasterised onto it, and the ESRI ASCII grid it is written out as (GDAL and QGIS read it as is).

Row 0 is the northernmost, column 0 starts at -180 deg, as in an equirectangular map image.

Functions:

- `centres()`: (lon, lat) of every cell centre, each an array of shape (height, width).
- `rasterise()`: Whether each cell centre lies inside the geometry.
- `at()`: The value of the cell holding (lon, lat).
- `nearest()`: For every cell, the nearest of a set of points: (cell indices into the flattened grid, point indices, km on the sphere), cells beyond reach_km left out. Points are repeated 360 deg east and west so a cell finds one across the antimeridian; the nearest is picked in the lon/lat plane, its distance then measured on the sphere.
- `write_png16()`: values as a 16-bit greyscale PNG, low as black and high as white.
- `write_png8()`: values as an 8-bit greyscale PNG, low as black and high as white, rounded away from sea level: up above 0 m, down at or below, so no land turns to sea or sea to land. The 8-bit form a drawing program reproduces exactly; Inkscape rounds a 16-bit one with a bias.
- `write()`: values as an ESRI ASCII grid, NaN as NODATA, with the CRS beside it in a .prj when given.
- `read_png16()`: The values a Grid wrote with write_png16, black as low and white as high. Only that form is read: 16-bit grey, unfiltered rows.
- `great_circle()`: km between points, by the haversine formula.

### `history.py`

Where a phase's plates overlapped and pulled apart, accumulated over its snapshots: on a fixed grid, the Myr each cell lay under two or more plates (convergence) and under none (divergence). Cells are places, not crust -- the crust moves on with its plate -- so this is a footprint of where the action was, the raw input for deciding where mountains rise.

Functions:

- `footprint()`: (overlap_myr, gap_myr) arrays over the grid.

### `koppen.py`

Köppen-Geiger climate classes from monthly temperature and precipitation.

The rules are Kottek et al. 2006, "World Map of the Köppen-Geiger climate classification updated", https://doi.org/10.1127/0941-2948/2006/0130, with two generalisations for other worlds: a "month" is a twelfth of the body's year, and summer is each cell's warmest six of them rather than a calendar half-year. Thresholds are in Earth months and years, so precipitation comes in mm per 30 days.

Classes are numbered and coloured as in Beck et al. 2018, https://doi.org/10.1038/sdata.2018.214, so a map can be compared with theirs code for code; their legend has no As (it is merged into Aw), so As is 31, in a colour of our own between Am and Aw.

Constants:

- `CLASSES`: (code, name, (r, g, b)), Beck et al. 2018's legend plus As.

Functions:

- `classify()`: Class codes of every cell: temperature (12, ...) monthly means in deg C, precipitation (12, ...) in mm per 30 days.

### `noise.py`

Seeded fractal noise on the sphere, for the detail no boundary profile draws. Evaluated at each cell's 3D unit vector rather than its lon/lat, so there is no seam at the antimeridian and no pinching at the poles.

The base is Perlin's improved gradient noise (Perlin 2002, "Improving Noise", https://doi.org/10.1145/566654.566636): gradients from the twelve edge directions of a cube, blended by the quintic fade 6t^5 - 15t^4 + 10t^3. A hash of the lattice point stands in for his permutation table, so any seed works without storing one. fbm sums octaves of doubling frequency and halving amplitude; ridged folds each octave at zero (1 - |n|), the sharp crests of mountain noise.

Constants:

- `CHUNK`: Cells evaluated at once, to keep the eight lattice corners in memory.

Functions:

- `lattice_hash()`: A well-mixed unsigned hash of integer lattice points (..., 3).
- `perlin()`: Gradient noise, about -1..1, at points of shape (n, 3).
- `fbm()`: Octaves of noise summed and normalised: about -1..1, or 0..1 ridged.
- `on_sphere()`: fbm at every cell of the grid, through its 3D unit vector, scaled to mean 0 and standard deviation 1 over the globe: raw fbm spreads only about 0.15, and ridged noise centres near 0.64, not 0.5.

### `ocean.py`

Wind-driven ocean currents and coastal upwelling, from a body's surface winds, its sea and its rotation.

The wind's torque on the sea drives one gyre per basin between the trades and the westerlies, and because the Coriolis parameter grows with latitude (the beta effect) each gyre's return flow is squeezed against the western side of its basin: the Gulf Stream and the Kuroshio. Both follow from the Stommel model of the wind-driven circulation, Stommel 1948, https://doi.org/10.1029/TR029i002p00202, which is solved here for the transport streamfunction psi over the sea:

```
r laplacian(psi) + beta d(psi)/dx = curl(tau) / rho_water
```

with psi = 0 on land, tau the wind stress by bulk drag and r the bottom friction, set so the western boundary layer r / beta is BOUNDARY_CELLS grid cells wide, as the grid must resolve it. Along a coast where the wind drives the surface water offshore (Ekman transport, tau x k / (rho f)), cold water wells up from below: the Humboldt, Benguela and California coasts.

Known limits: no Antarctic Circumpolar Current (psi = 0 on both sides of a passage lets nothing through), no equatorial cold tongue (Ekman transport is singular at the equator), no thermohaline overturning, and the plane is the lon/lat grid with the sphere's metric terms left out.

Constants:

- `DRAG`: Bulk drag coefficient of wind on the sea surface.
- `BOUNDARY_CELLS`: Width of the western boundary current in grid cells.
- `ISLAND_CELLS`: Land patches of fewer cells than this count as sea for the currents, or every islet would be a wall the gyres must go around.
- `CURRENT_LATITUDES`: Currents are solved within this latitude; beyond it the meridians converge too fast for the plane approximation.
- `EKMAN_LATITUDE`: No Ekman upwelling this close to the equator, where f vanishes.
- `RELAXATION`: Over-relaxation factor and convergence of the SOR solve.

Functions:

- `currents()`: ((east, north) transport per unit width in m2/s, (2, rows, cols); the streamfunction psi in m3/s, rows x cols). wind is the annual mean surface wind (2, rows, cols) in m/s; start a previous psi to begin from; open_water open_sea(sea), when already worked out.
- `stress()`: Wind stress (2, rows, cols) in N/m2, by bulk drag on air of the body's surface pressure at 288 K.
- `curl()`: d(tau_north)/dx - d(tau_east)/dy, centred, rows north first.
- `open_sea()`: The sea with land patches under ISLAND_CELLS cells counted as sea.
- `upwelling()`: Offshore Ekman transport (m2/s) of every coastal sea cell, where the wind drives the surface water away from the coast; 0 elsewhere.

### `orogeny.py`

Relief raised or cut by the plate boundaries, in metres on an Earth-like world (dem.py scales it by gravity).

Every cell takes, for each kind of boundary, its nearest boundary sample of that kind and the profile across it at its signed distance x (km, positive on the side the sample's normal points to: the overriding plate). Each kind is its own field, so a cordillera inland of a trench is not cut off where some other boundary happens to be nearer; where kinds meet, the highest uplift and the deepest cut win. Profiles are heuristics shaped on Earth, not results of a model; the numbers below are where to tune them:

```
collision   a flat-topped range on both sides, higher and wider with
            shortening S (Himalaya-Tibet: S ~2500 km, ~5 km plateau)
subduction  a trench offshore, a cordillera inland (Andes)
arc         a trench, an island arc on the overriding side (Marianas)
rift        a valley between raised shoulders (East Africa)
transform   a narrow fracture valley
ridge       nothing: seafloor.py's age-depth already raises ridges
```

Constants:

- `REACH`: km beyond which no boundary shapes the ground.
- `BLUR`: km of box blur, twice over, on the summed relief: where the nearest sample switches to another boundary line of a different shortening the profiles meet in a straight seam, which this smooths away.

Functions:

- `relief()`: Metres of relief on the grid from the classified boundary samples: the highest uplift any kind raises plus the deepest cut any kind makes. Summing kinds stacked a collision on a cordillera on an arc, 13.8 km.
- `blurred()`: Two passes of a box blur BLUR km wide, east-west wrapping round the antimeridian, north-south held at the poles.
- `nearest()`: (signed distance km, shortening km) of each cell to its nearest sample, NaN beyond REACH; the sign says which side of it the cell is.

### `phase.py`

Reading one tectonics phase as shamash-core lays it out, the input of every algorithm here:

```
<phase>/gplates/tectonics.json         duration, step, the plates' rotations
<phase>/reconstructed/<kind>_<t>Ma.geojson   plates and continents every step
<phase>/next/plates.geojson            the present with gaps shared along ridges
```

Geometries are lon/lat shapely shapes within [-180, 180], keyed by plate id.

Functions:

- `plates()`: {plate_id: geometry} of a GeoJSON of plates; a plate in several features (or parts) becomes one geometry.
- `land()`: All continents of a GeoJSON as one geometry.
- `times()`: Every snapshot time of the phase, oldest first.

### `reconstruction.py`

Reconstruct one tectonics phase: the plates and continents drawn at `duration` Ma, each plate turned about its Euler pole at a constant rate until the present (0 Ma), where its arrow ends.

Its input is what `shamash map tectonics` writes into <phase>/gplates/: tectonics.json (duration, step, every plate's pole and total angle), plates.geojson and continents.geojson (lon/lat, densified to 1 deg). It splits each continent along the plates it lies on, resolves the slivers of imperfect snapping, and writes:

- <phase>/reconstructed/{plates,continents}_<t>Ma.geojson every `step` Myr from `duration` to 0 Ma, which shamash-core brings back into QGIS and Inkscape. The 0 Ma pair is also the plates in present-day coordinates, as GPlates keeps features, so GPlates opens them beside rotations.rot. - <phase>/next/{plates,continents}.geojson: the 0 Ma state as the drawing of a next phase (`ridges.next_state`).

Overlap and gap are reported as a percentage of the surface, for the drawing too: plates that should tile the globe show 0% of each there, and a large overlap is an edge read the wrong way round (one wider than 180 deg).

Functions:

- `snapshot()`: {(plate_id, name): polygons} of features, ((plate_id, name), pieces) pairs as drawn at `duration` Ma, turned to t Ma; plate 0 and plates without a pole stand still.
- `split_continents()`: ((plate_id, name), polygons) per piece of a continent on a plate, carried by that plate; whatever lies on no plate stays fixed (plate 0), with a warning.
- `times()`: duration, duration - step, ..., 0 Ma.
- `write_geojson()`: pieces: ((plate_id, name), polygons) pairs, one feature each.

### `ridges.py`

A phase's present as the drawing of the next one: rigid plates made to tile the globe again. Where they overlap, the plate carrying more continent keeps the ground, as oceanic crust is what subducts; where they pulled apart, the gap is new seafloor, shared between the plates around it along the line equidistant from them -- the mid-ocean ridge.

Constants:

- `RIDGE_SAMPLING`: Spacing, degrees, of the points along a gap's edge from which its new seafloor is shared out between the plates around it.

Functions:

- `next_state()`: The present as the drawing of a next phase: (plates, continents, seafloor). Plates are made disjoint, the one carrying more continent keeping an overlap, and grown over the gaps between them (`ridged`); continents that touch are merged into one landmass each, under the name of their largest part. seafloor is the share of the surface the gaps covered.
- `ridged()`: Plates grown over the gaps between them, each gap shared out along its ridge. Returns ({key: polygons}, the share of the surface the gaps covered). Distances are taken in the lon/lat plane, so a ridge near a pole is skewed towards it, and a gap cut by the antimeridian is shared out on each side separately.

### `rotation.py`

Plates turned rigidly about their Euler poles, as lon/lat polygons.

A finite rotation about a pole carries every point of a plate along a small circle around it (Cox & Hart, *Plate Tectonics: How It Works*, 1986, ch. 4); the rotation matrix is Rodrigues'. Turning the vertices is the easy part; the result has to come back as lon/lat polygons within [-180, 180], cut at the antimeridian and closed through a pole a plate now covers. So a polygon is first cut into `CELL`-degree pieces, each far smaller than a hemisphere: each ring of a turned piece then runs the short way between its vertices and winds around a pole either not at all or once. When it does, it is closed through the pole on its inside, which its orientation tells: a rotation keeps it, and the lon/lat plane it was drawn in shows it.

An edge turned within its own great circle's plane -- a meridian edge turned about an axis on the equator 90 deg from it, as an arrow drawn along a meridian does -- passes exactly over a pole, where longitude is undefined. Every rotation is therefore composed with `NUDGE`, a turn too small to see, so that no edge does; one passing close by is split until its way around the pole is followed.

Constants:

- `CELL`: Size, degrees, of the pieces a polygon is cut into before it is turned.
- `DENSIFY_DEGREES`: Longest edge, degrees, of a piece: as long as the drawn edges are.
- `WIDEST_STEP`: An edge turned to span more longitude than this is split along its great circle, so its path around a pole is followed, not cut short.
- `SPLITS`: How often such an edge is halved before it counts as passing over a pole.
- `JOIN_GRID`: Grid, degrees, the turned pieces are joined on (snap rounding): pieces next to each other share an edge only to the last few bits, and joined exactly they would leave cracks through the plate.
- `NUDGE_POLE`: Generic axis and angle, degrees, of the turn every rotation is composed with; 1e-6 deg is about 11 cm on Earth.

Functions:

- `matrix()`: The rotation by `angle` degrees, right-handed about the pole at (pole_lat, pole_lon) degrees, as a 3x3 matrix (Rodrigues' formula).
- `unit()`: (n, 3) unit vectors of lon/lat arrays in degrees.
- `lonlat()`: (lon, lat) arrays in degrees of (n, 3) vectors.
- `folded()`: A lon/lat shape folded into [-180, 180]: what lies beyond the antimeridian, as a ring unwrapped across it does, moves 360 deg back.
- `pieces()`: A lon/lat geometry within [-180, 180] cut along the `CELL` grid, every edge split to `DENSIFY_DEGREES` in the plane it was drawn in. Pieces next to each other share their vertices, so they join up again once turned.
- `rotated()`: The pieces turned by a rotation matrix, as polygons within [-180, 180] x [-90, 90]. `what` names them when an edge cannot be followed.
- `_ring()`: One drawn ring turned, as a polygon in one continuous run of longitude, closed through the pole it winds around if it does.
- `_signed_area()`: Shoelace area of a closed ring: positive when anticlockwise.
- `_followed()`: Turned ring vertices with every edge spanning more than WIDEST_STEP of longitude split along its great circle until none does.

### `seafloor.py`

Seafloor age and depth at the present of one tectonics phase.

Rigid plates leave the ocean they open as a gap; shamash-core's next/ shares each gap between the plates around it along a mid-ocean ridge. In each plate's half of a gap the crust is youngest at the ridge and as old as the phase at the plate's edge, where the gap began to open when the phase started:

```
age = duration * d / (d + e),  d: distance to the ridge, e: to the edge
```

which is exact for constant, symmetric spreading between plates that started out adjacent -- every drawing that tiles the globe. Distances are taken in the lon/lat plane, so a ratio near a pole is skewed. Ocean floor that already existed when the phase began is `duration + initial_age` old; continents have no seafloor age (NaN).

Depth is GDH1, Stein & Stein 1992, https://doi.org/10.1038/359123a0: 2600 + 365 sqrt(t) m below 20 Myr, 5651 - 2473 exp(-0.0278 t) m after.

Constants:

- `INITIAL_AGE`: Myr: how old the ocean floor that a phase starts with is assumed to be.

Functions:

- `polygonal()`: The polygons of an overlay result, without the stray lines and points a GeometryCollection carries along shared edges.
- `depth()`: Metres below sea level for a seafloor age in Myr (GDH1).

### `tiling.py`

How well a phase's plates tile the globe: the share of the surface they overlap on and leave uncovered, measured in Lambert's cylindrical equal-area plane, and the slivers of imperfect snapping along their shared edges, resolved without asking. Rigid plates that tile the globe when drawn overlap where they converged and leave gaps where they diverged, by the same area.

Constants:

- `SPHERE`: The whole sphere in the plane of longitude and sine of latitude.
- `NOTICEABLE`: Overlaps and gaps in a drawing smaller than this fraction of the surface are not listed one by one (about 51 000 km2 on an Earth-sized world).
- `LISTED`: How many of them are printed, largest first.
- `SLIVER_SHARE`: An overlap or gap is a sliver of imperfect snapping, resolved without asking, when it is under this share of the smallest plate it touches. On the first real drawing every one of 205 slivers was 4% or less, and the two real mistakes (a plate drawn twice, a small plate drawn inside a big one) were 98% and 99%.
- `SLIVER`: Fragments smaller than this (square degrees) are slivers of a boundary drawn slightly off, not land.

Functions:

- `parts()`: The polygons of whatever an overlay returned, slivers dropped, and sliver holes filled.
- `surface_fraction()`: Area on the sphere, as a fraction of it: lon/lat polygons measured in Lambert's cylindrical equal-area plane (longitude, sine of latitude).
- `tiling()`: (overlap, gap) of {key: polygons}, as fractions of the surface.
- `plate_label()`: A plate as the user finds it in QGIS: id, name and fids.
- `drawn_world()`: Where plates are drawn: shamash-core holds them within the polar limit.
- `without_slivers()`: The drawing, (plate_id, name, shape, fids) tuples, with the slivers along its shared edges resolved, and how much of the surface that moved: (drawn, overlap, gap). An overlap sliver stays with the plate of lower id; a gap sliver joins the neighbour it shares the longest border with. Anything larger is left as drawn.
- `drawing_problems()`: Every noticeable overlap and gap between the drawn plates, largest first, located and naming the plates' ids and QGIS fids.

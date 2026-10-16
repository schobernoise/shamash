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


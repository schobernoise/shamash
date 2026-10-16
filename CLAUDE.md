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

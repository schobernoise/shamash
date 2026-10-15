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
  don't add a utils module.
- **numpy and shapely, nothing else.** No GDAL, QGIS or pygplates: it runs in the
  pygplates venv (`~/.local/share/shamash/gplates-venv`, Python 3.13), installed
  editable. shamash-core never imports it either; it will run it, as it runs
  `build_tectonics.py`.
- No test suite: verify by running against a real phase and looking at the
  grids in QGIS (or rendered offscreen with PyQGIS, `/usr/bin/python3` on Arch).

## Input

A phase directory as shamash-core writes it: `gplates/tectonics.json` (duration,
step, poles), `reconstructed/{plates,continents}_<t>Ma.geojson` (valid lon/lat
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

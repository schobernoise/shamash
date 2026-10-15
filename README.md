# shamash-orogen

Algorithms that turn a plate-tectonic history into terrain. Its input is one
tectonics phase as [shamash-core](https://codeberg.org/schobernoise/shamash-core)
lays it out (`<body>/tectonics/phase-N/`: the GPlates rotations, a snapshot of
plates and continents every few Myr, and the present with new seafloor shared
along mid-ocean ridges); its output is global lon/lat grids that GDAL and QGIS
read directly.

Plain Python with numpy and shapely. It never imports GDAL, QGIS or pygplates,
so it runs in any Python that has those two, such as the one shamash-core uses
for pygplates:

```bash
uv pip install --python "$GPLATES_PYTHON" -e ~/Dev/projects/shamash-orogen
```

## Algorithms

One verb each, all `python -m orogen VERB PHASE OUT [--resolution DEG] [--crs WKTFILE]`:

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
- **`orogeny`**: the relief the boundaries raise or cut, Earth-shaped
  heuristic profiles across each kind (flat-topped collision ranges, trench and
  cordillera, trench and island arc, rift valley). Writes `relief.asc`.
- **`dem`**: everything composed: continental lowlands rising inland, shelf
  and slope down to the age-depth ocean floor, the boundaries' relief, and
  fractal noise on the sphere, rougher where the ground was raised; relief and
  noise scaled by Earth's gravity over `--gravity`, clipped to `--range`.
  Writes `dem.png` (16-bit, `--range` spans black to white), `dem_8bit.png`
  (the same rounded away from sea level, for a drawing program to reproduce
  exactly) and `dem.json`,
  and with `--asc` the float grid `dem.asc`. ea's phase 1 at 0.1°: 2 minutes.

`--crs` takes the body's geographic CRS as WKT (shamash-core's
`qgis/project.json` holds it) and writes it beside each grid as a `.prj`.

## Roadmap

- [x] Seafloor age and depth, convergence footprint (0.5° in seconds)
- [x] Plate boundaries classified from relative Euler velocities: collision,
      subduction, island arc, rift, transform
- [x] Mountain, trench and arc profiles from them
- [x] One global DEM at 0.1°, as a 16-bit PNG
- [ ] Erosion: the ranges are smooth heuristic profiles plus noise, with no
      valleys cut by water
- [ ] More than one phase: ocean floor and mountains carried from phase to
      phase instead of each phase starting fresh
- [ ] `shamash map terrain`, writing the inputs and running this

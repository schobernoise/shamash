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

`--crs` takes the body's geographic CRS as WKT (shamash-core's
`qgis/project.json` holds it) and writes it beside each grid as a `.prj`.

## Roadmap

- [x] Seafloor age and depth, convergence footprint (0.5° in seconds)
- [ ] Plate boundaries classified from relative Euler velocities: collision,
      subduction, island arc, rift, transform
- [ ] Mountain, trench and arc profiles from them
- [ ] One global DEM at 0.1°, as the 16-bit height PNG shamash-core reads
- [ ] `shamash map terrain`, writing the inputs and running this

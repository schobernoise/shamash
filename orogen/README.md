# shamash-orogen

Algorithms that turn a plate-tectonic history into terrain: the
reconstruction of the plates themselves, and from it global lon/lat grids that
GDAL and QGIS read directly. Its input is one tectonics phase as
[shamash-core](../core) lays it out
(`<body>/tectonics/phase-N/`: the plates and continents as drawn and every
plate's Euler pole; then a snapshot of them every few Myr, and the present with
new seafloor shared along mid-ocean ridges). shamash-core depends on it and
calls it in-process.

Plain Python with numpy, scipy and shapely; it never imports GDAL, QGIS or pygplates:

```bash
uv pip install --python ../core/venv/bin/python -e .
```

## Algorithms

One verb per algorithm, `python -m orogen VERB PHASE OUT`. What each does is in [docs/orogen/algorithms.md](../docs/orogen/algorithms.md).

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
- [x] `shamash map terrain`, writing the inputs and running this
- [x] The reconstruction itself, replacing pygplates (2026-10-16)
- [x] A climate model with Köppen-Geiger classes (2026-10-16)
- [x] Wind-driven ocean currents and coastal upwelling (2026-10-16)
- [ ] Climate: monsoons - the rain belt reaches 25 N over India since
  2026-11-01 and Kolkata is five times wetter, but its wet season is two
  months where the real one is five, so this stays open
- [ ] Climate: a North Atlantic Drift that reaches Norway, cloud-albedo
- [x] Release to PyPI, since shamash-core depends on it (0.3.0, 2026-10-20)

## Licence

Copyright (C) 2026 Fabian Schober. Free software under the [GNU Affero General Public License, version 3 or later](LICENSE).

---
tags:
title: Import own World
cover:
draft: true
updated: 2027-01-01T20:30:00
ai-written: true
---
Maps of a world you already have can replace parts of the simulation: its land, its plates, the areas a step runs in, its cities and its texture. This page says what each drawing must hold, how to bring it in, and what shamash checks.

## Map Import

**Map Import** in the top bar takes one or more files for a body, shows a report for each, and places nothing until you press **Place**. `shamash map import` does the same from the command line.

| Intent | File | Goes into |
|---|---|---|
| **Land for the terrain** (`--as land`) | polygons, GeoPackage or GeoJSON | `<body>/continents.gpkg` |
| **Starting plates and continents** (`--as plates`) | polygons, GeoPackage or GeoJSON | `<body>/tectonics/temp/plates.gpkg` |
| **Texture image** (`--as texture`) | PNG, TIFF or JPEG | `<body>/texture/<snapshot>/texture.png` |

The file replaced is kept as `.bak`. Land and plates cannot be placed together, nor two files of one intent.

### Formats

- **GeoPackage** (`.gpkg`): pick the layer that holds the drawing.
- **GeoJSON** (`.geojson`, `.json`): a FeatureCollection, read as one layer named after the file.
- **Longitude and latitude in degrees**, within ±180° and ±90°, in the body's own CRS or EPSG:4326. A projected CRS is refused, never converted.
- **Image**: the whole globe in equirectangular projection, so exactly twice as wide as high, at most 21600 × 10800 pixels. Georeferencing is not read. The image is resampled to the body's width.
- **Download skeleton project** (`--skeleton PATH`) gives you an empty GeoPackage to draw in, with the right layers and fields, a graticule every 10° and the antimeridian.

### Fields

Each field is read from the column of its own name, or from one you choose (`--field plate_id=PLATEID1`).

| Field | For | Meaning |
|---|---|---|
| `name` | land, plates | any text |
| `plate_id` | plates | a whole number, not 0, the fixed reference every plate moves against. Plates without one are numbered from 101. Polygons with the same number are one plate |
| `direction` | plates | where the plate's centre moves to, in degrees clockwise from north |
| `speed` | plates | how fast its centre moves, in mm a year, never negative |
| `spin` | plates | how it turns about its centre, in degrees per million years, counter-clockwise seen from above |

A plate whose motion is left empty stands still. All polygons of one plate must give the same motion, or none. In plates, a second layer may hold the continents that ride on them (`--continents-layer`).

### When the drawing is

In the app, land and plates are the **end of a new [[snapshots|snapshot]]**: you set how long it lasts, and the plates are turned back from your drawing to find its start. `--duration MYR` does this on the command line. Without it the land only replaces the one Terrain builds on, and the plates are the start of the next snapshot.

Plates that stand still show no movement. The app then offers **Give them motion** (`--give-motion`), fitted to the body's [[mantle-convections|convection]].

### The report

- **Land**: its share of the surface beside Tectonics' `continental_fraction`.
- **Plates**: how much they overlap or leave open, which ones stand still, and every problem in their motion. A motion problem refuses the import.
- **Clean**: invalid polygons are repaired and very thin spikes removed. Each changed polygon is listed with the change in its area.

`--check` prints the report and places nothing:

```bash
shamash map import . --file drawn.gpkg --as plates --continents-layer continents --field plate_id=PLATEID1 --check
```

## Drawing in QGIS

`shamash map qgis` and then `<body>/qgis/build_project.py` make the body's QGIS project (see the [[cli-guide|command-line guide]]) and the files you draw in:

| File | Layer | Draw | Fields | Used by |
|---|---|---|---|---|
| `<body>/tectonics/temp/plates.gpkg`, or the snapshot's folder once it is built | `plates` | polygons that cover the globe | `name`, `plate_id`, `direction`, `speed`, `spin` | Tectonics |
| same file | `continents` | polygons, anywhere on the plates | `name` | Tectonics |
| `<body>/continents.gpkg` | `continents` | polygons of land | `name` | Terrain and generated plates, while `terrain.continents` is 1 |
| `<body>/areas.gpkg` | `areas` | polygons, each one an area | `name` | the `area` setting of Terrain, Erosion, Hydrology, Deserts and Networks |
| `<body>/networks/cities.gpkg` | `cities` | points | `name`, `population` (empty: the largest size still free) | Networks |

- **Snapping**: switch it on, so neighbouring plates share their edges. Overlaps and gaps under 10 % of the smaller plate they touch are closed for you. Larger ones stay, and the log lists the ten largest with their place.
- **Across the antimeridian**: set the map's CRS to *Equirectangular, clon = 180*, for a polar plate to *North Polar* or *South Polar*. The layer itself stays in the body's CRS.
- **Long edges**: an edge wider than 180° of longitude is read the short way round. Add a vertex in its middle.

Changed plates, land or cities turn their layer [[layers|stale]], and so does deleting `cities.gpkg`. Changed areas do not. `continents.gpkg` counts only while `terrain.continents` is 1. Plates generated for the first snapshot and not drawn on then need **Regenerate plates**, as long as there is only that snapshot.

## Plates fitted to your land

While `terrain.continents` is 1, generating plates fits them to `continents.gpkg`:

- No plate boundary cuts a continent, except across a neck narrower than about 300 km.
- The plates move towards downwellings in the open ocean, far from the land. Convection wells placed by hand are left out.
- A continent with at least 80 % of all land breaks up, into pieces of at least a tenth of it.
- No plate turns more than 90° over the snapshot, or 45° when a continent breaks up.

`tectonics.drawn` says when your land is. At 1 it is the end of the snapshot. At 0 it is the start: generating the plates then sets `terrain.continents` back to 0, and Terrain builds on the land where the plates have carried it.

## When a file is refused

| Message | What to do |
|---|---|
| `is in a projected CRS`, `has the CRS …` | save the layer in the body's CRS or EPSG:4326 |
| `has no longitude/latitude CRS` | set the layer's CRS and save it again |
| `must hold polygons`, `must hold points` | the features named are of another kind, often lines: draw them again |
| `has coordinates outside longitude ±180 / latitude ±90` | the drawing runs past the antimeridian or a pole: cut it there |
| `has invalid polygons` | the outline crosses itself. QGIS's *Fix geometries* repairs most. Map Import does it by itself |
| `no layer` | the file holds the layers listed: choose one of them, or rename yours |
| `has no column` | a field is read from a column the layer doesn't have |
| `plate_id must be a whole number` | the features named hold text or fractions |
| `it moves at … mm/yr but has no direction` | give the plate a `direction` |
| `give different direction, speed or spin` | give every polygon of that plate the same motion |
| `holds no continents` | `terrain.continents` is 1, but nothing is drawn in `continents.gpkg` |
| `a whole globe is twice as wide as high` | crop or extend the image to 2:1 |
| `has no tectonic snapshot yet` | placing the land also generates plates and builds Tectonics: answer yes, or pass `-y` |

> [!info] Sources and Further Reading
> #### Sources
> - [Gurnis (1988), *Large-scale mantle convection and the aggregation and dispersal of supercontinents*](https://doi.org/10.1038/332695a0)

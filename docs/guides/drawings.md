---
tags:
title: Drawings
cover:
draft: false
updated: 2026-12-11T19:36:42
---
Some of a world's maps can come from your own drawing instead of a simulation: the starting plates and their continents, the land the terrain is built on, the areas a step runs in, and cities you place yourself. This page is the standard those drawings follow: where each one lives, what it holds, and what shamash checks when it reads it.

## Format and coordinates

- **GeoPackage** (`.gpkg`), one file per drawing, with a named layer inside. shamash creates each file, empty and with the right fields, when it builds the body's QGIS project (**Assemble** in φ, or `shamash map qgis`), so the easiest way to draw is in that project.
- A drawing made elsewhere, as GeoPackage or GeoJSON, comes in through **Map Import** (see [[#Importing a drawing|Importing a drawing]]).
- **Longitude and latitude, in degrees**: the body's own CRS (*<Body> - Sphere / Ocentric*, which the files are created in) or EPSG:4326. Any other geographic CRS is read as longitude/latitude too. A projected CRS is refused, never converted: a layer saved in the polar or equirectangular views' CRS would otherwise be read as metres taken for degrees.
- Every coordinate lies within longitude ±180° and latitude ±90°.

## The drawings

| File | Layer | Draw | Fields | Read by |
|---|---|---|---|---|
| `<body>/tectonics/temp/plates.gpkg` | `plates` | polygons that together cover the globe, without gaps or overlaps | `name`; `plate_id` if you want to choose it; the motion as `direction` (degrees clockwise from north), `speed` (mm/yr) and `spin` (degrees per Myr, anticlockwise seen from above), all at the plate's centre. Empty means the plate stands still | Tectonics |
| same file | `continents` | polygons of continental crust, anywhere: they ride on the plates they lie on | `name` | Tectonics |
| `<body>/continents.gpkg` | `continents` | polygons of land | `name` | Terrain, with `terrain.continents: 1`; Generate plates fits the plates to it |
| `<body>/areas.gpkg` | `areas` | polygons; each feature is one area, chosen by its fid | `name` | Terrain, Erosion, Hydrology, Deserts and Networks, with their `area` setting or `--area FID` |
| `<body>/networks/cities.gpkg` | `cities` | points | `name`; `population`, or empty for the largest size left in the city ranks | Networks |
| `<body>/tectonics/temp/plates.gpkg` | `motion` | lines, one arrow per plate (projects from before 2026-10-20 only) | `plate_id` | Tectonics, which turns each arrow into the plate's `direction`, `speed` and `spin` and stops reading the layer |

### Plates and continents

The drawing in `temp/` is the planet `duration` Myr ago (200 by default, `tectonics.duration` in `map.yml`); each plate's motion carries it to the present. With `tectonics.drawn: 1` it is the present instead, see [[#The reverse run|The reverse run]]. `shamash map plates` (the hammer in φ) fills the same layers with generated plates, which you can edit; it refuses to replace a drawing unless told to (`--overwrite`, which keeps the drawing as `plates.gpkg.bak`).

- **Use snapping** (*Project → Snapping Options*, snap to vertices and segments) so neighbouring plates share their edges.
- **Across the seam and over the poles.** QGIS cannot pan past ±180°. To draw a plate across it, switch the canvas CRS (bottom right) to *<Body> - Sphere / Ocentric / Equirectangular, clon = 180*, where the seam is in the middle of the map; for a polar plate, to *North Polar* or *South Polar*. All are in the user-defined list. Save the layer in the body's CRS: QGIS keeps the layer's own CRS when you only change the canvas.
- **No single edge may be wider than 180° of longitude.** shamash reads every edge the short way round; add a vertex in the middle of a long one.
- `plate_id` 0 is the fixed reference every plate moves against, so it cannot be a plate. Plates without an id are numbered for you. Several features with the same `plate_id` are one plate, and must give the same motion.
- Save the edits (the pencil icon).

## What is fixed for you

When Tectonics reads the plates:

- **Slivers**: an overlap or gap under 10% of the smaller plate it touches is snapping that missed, and is shared out without asking. The run prints how much of the surface that was.
- **Needles and cracks** narrower than about 0.1 m (on an Earth-sized world) are cleaned from every plate and continent.
- **Vertices at the poles** are held at 89.99° of latitude.

Larger overlaps and gaps are not fixed. The run prints the ten largest, with the plates, their fids and a point inside each, and counts the rest. For example:

```
as drawn (200 Ma) the plates overlap on 1.20% of the surface and leave 0.40% uncovered
  0.95% overlap: plates 104 Laurentia (fid 3) and 107 (fid 6), around (-62, 41)
  0.40% gap: no plate, around (12, -8)
```

## Importing a drawing

**Map Import** (Σ's top row) or `shamash map import` reads a layer of a GeoPackage, a GeoJSON FeatureCollection or an image, and places it in the project:

- **Land for the terrain** (`--as land`): into `<body>/continents.gpkg`, and sets `terrain.continents: 1`. The report gives the land's share of the surface beside Tectonics' `continental_fraction`. Terrain needs a tectonic snapshot; on a body without one, placing the land also generates plates fitted to it and builds Tectonics, after asking (`-y` answers yes); see [[#Plates fitted to drawn land|Plates fitted to drawn land]].
- **Starting plates and continents** (`--as plates`, with `--continents-layer` for the continents): into `<body>/tectonics/temp/plates.gpkg`. When there is no `temp/` but snapshots exist, `temp/` is started from the latest one first. The report gives the plates' overlaps and gaps as Tectonics will see them, and plates without motion; a motion problem refuses the import.
- **Texture image** (`--as texture`): an equirectangular image of the whole globe (twice as wide as high, ±180° by ±90°; PNG, TIFF or JPEG, at most 21600 × 10800 pixels), resampled to the body's width and placed as the current snapshot's `<body>/texture/<snapshot>/texture.png` (`--snapshot` for another; Map Import takes the latest). Georeferencing tags are not read: an image that is not 2:1 is refused, never guessed. A body needs neither a DEM nor a climate for it. An imported texture stays when the world changes, so its coasts may drift from the terrain's; building all leaves it, and painting it (the hammer in φ, which asks first, or `shamash map texture --overwrite`) keeps it as `texture.png.bak`.

The file replaced is kept as `.bak`. Each field (`plate_id`, `name`, `direction`, `speed`, `spin`) is read from a column of your choice, by default the one of its own name (`--field plate_id=PLATEID1`). A GeoJSON is one layer, named after the file; its `crs` member, when it has one, must be CRS84, EPSG:4326 or the body's CRS.

Invalid polygons are repaired, needles cleaned, and every feature that changed is listed (under **Clean**) with the change in its area; a feature with nothing left is left out. The other checks of [[#Format and coordinates|Format and coordinates]] refuse the file as usual. `--check` reports without placing anything.

**Download skeleton project** (`--skeleton PATH`) writes an empty GeoPackage in the body's CRS to draw in: `plates` and `continents` with their fields, a graticule every 10° and the antimeridian.

```
shamash map import . --file drawn.gpkg --as plates --continents-layer continents --field plate_id=PLATEID1 --check
shamash map import . --file land.geojson --as land -y
```

## Plates fitted to drawn land

With `terrain.continents: 1` and land in `<body>/continents.gpkg`, **Generate plates** (`shamash map plates`) fits the plates to the drawing instead of generating them freely:

- No plate boundary cuts a drawn continent, except across a neck narrower than about 300 km. Each continent rides on one plate with its shelf (88 km).
- The plate count and the spread of their sizes are like generated plates'. One continent larger than a quarter of the sphere keeps a plate larger than generated plates ever are.
- The plates move towards downwellings placed in the open ocean, farthest from the land (Gurnis 1988, https://doi.org/10.1038/332695a0). Convection wells placed by hand in map.yml are left out.
- When one continent holds at least 80 % of the land, it is a supercontinent and breaks up: an upwelling under it, and fragments of at least a tenth of it.
- Each plate turns at most 90° over the snapshot, 45° when the drawing breaks up, so the fragments drift apart rather than closing again. The log gives the plates' average speed beside the one Tectonics asks for, which is lower under these limits.

With `tectonics.drawn: 0` (the default) the drawing is the land at the start of the first snapshot: generating sets `terrain.continents` back to 0, and Terrain builds on the land where the plates have carried it. Regenerating after that makes plates without the drawing; the Regenerate plates button then shows a warning dot, and setting `terrain.continents` to 1 fits them to it again.

With `tectonics.drawn: 1` the drawing is the land at the end of the first snapshot: `terrain.continents` stays 1, and the plates are turned back from it ([[#The reverse run|The reverse run]]). A drawn supercontinent still breaks up, so its fragments overlap at the start.

## The reverse run

`tectonics.drawn` says when a snapshot's drawing is. At 0 (**at the start**, the default) it is the planet `duration` Myr before the snapshot, and the plates move on from it. At 1 (**at the end**) it is the snapshot itself: each plate is turned back about its Euler pole for the start, and the build runs forward from there, so the snapshot ends exactly at the drawing.

- The frames before 0 Ma show the plates as they turn back: they overlap where seafloor is born later at the ridges and leave gaps where seafloor is consumed later at the trenches, together about a third of the surface after 200 Myr at Earth's speeds. The 0 Ma frame and the next snapshot's start are the drawing.
- The crust starts with every sample on a plate: continental crust on its own continent's plate, the ocean in an overlap or a gap on the nearest plate.
- It works on any snapshot. **Next snapshot** sets `tectonics.drawn` back to 0, since the new snapshot starts where the last one ended; set it to 1 again after redrawing the new snapshot's plates as its end.

## Error messages

Every check refuses the whole drawing and names the file. `<…>` is filled in.

| Message | What to do |
|---|---|
| `layer '<layer>' is in a projected CRS (<name>); drawings must be in longitude/latitude: the body's CRS or EPSG:4326` | Save the layer in the body's CRS: in QGIS, *Export → Save Features As…*, CRS *<Body> - Sphere / Ocentric*, then replace the file. |
| `layer '<layer>' has no longitude/latitude CRS (<name>); drawings must be …` | The file has no CRS, or one that is neither geographic nor projected. Set the body's CRS on the layer (*Layer Properties → Source*) and save it. |
| `layer '<layer>' must hold polygons; fids <…> are <kind>` (or points, or lines) | Those features are of the wrong kind, often lines traced instead of polygons. Delete them and draw polygons (or points for cities). |
| `layer '<layer>' has coordinates outside longitude ±180 / latitude ±90 (fids <…>)` | Those features run past the seam or a pole, usually because they were drawn in a shifted canvas CRS and saved in it. Redraw them inside ±180°, or save the layer in the body's CRS. |
| `layer '<layer>' has invalid polygons: fid <n> (<reason>), …` | The outline crosses itself (a bow tie) or a feature's parts overlap; the reason gives the point. In QGIS, *Vector → Geometry Tools → Check Validity* shows them, and the Processing Toolbox's *Fix geometries* repairs most. |
| `no layer '<layer>'; it holds <…>` | The file has no layer of that name. Rename the layer, or let shamash create the file again (move the old one away and run Assemble). |
| `missing` | The file does not exist: run Assemble, or `shamash map qgis`, to create it. |
| `not a GeoPackage (<…>)` | The file is damaged or of another format. Save the layer as GeoPackage. |
| `plates: plate_id 0 is the fixed reference every plate moves against; give the plate another id or leave it empty` | Change that `plate_id`, or clear it. |
| `plates: nothing drawn yet` | The `plates` layer is empty. Draw plates, or generate them. |
| `plate <id>: its features (fids <…>) give different direction, speed or spin` | Give every feature of that plate the same motion, or leave all but one empty. |
| `plate <id>: direction, speed and spin must be numbers` | One of them holds text. |
| `plate <id>: speed is <n> mm/yr; it cannot be negative` | Use a positive speed and turn the direction by 180° instead. |
| `plate <id>: it moves at <n> mm/yr but has no direction` | Give it a `direction`. |
| `motion fid <n>: …`, `motion fids <…> both move plate <id>; a plate takes one arrow` | Old projects only: fix or delete the arrow. Once a plate carries its motion as fields, arrows are no longer read. |
| `the first snapshot is drawn or seeded already; pass --overwrite to replace it (a drawn plates.gpkg is kept as plates.gpkg.bak)` | Generating would replace your drawing. Pass `--overwrite` if that is what you want. |
| ``holds no continents; draw them in QGIS's continents layer (`shamash map qgis` creates it) or set terrain.continents to 0`` | `terrain.continents` is 1 but `continents.gpkg` is empty. |
| `has no area fid <n> (fids: <…>); draw it in QGIS's areas layer or choose another` | The `area` setting names a feature that isn't there. Pick one of the fids listed, or 0 for everywhere. |
| `area fid <n> has no polygon` | That area feature has no geometry. Draw it, or delete the feature. |
| `city fid <n> has no point` | That city feature has no geometry. Place it, or delete the feature. |
| `is neither a GeoPackage (.gpkg) nor GeoJSON (.geojson, .json)` | Map Import reads only these two; save the layer as one of them. |
| `not GeoJSON (<…>)`, `must be a GeoJSON FeatureCollection`, `holds an item that is no Feature` | The file is damaged, or holds a single geometry or feature. Save the layer as GeoJSON from QGIS. |
| `has the CRS '<name>'; drawings must be in longitude/latitude: …` | Save the GeoJSON in EPSG:4326 or the body's CRS. |
| `has no column '<…>'` | A field is mapped to a column the layer doesn't have. Choose another, or none. |
| `plate_id must be a whole number; fids <…> are not` | Those `plate_id`s hold text or fractions. |
| `<n> problem(s) in the drawing: …` | The plates' motion, as in the `plate <id>: …` rows above. Fix them and import again. |
| `<Body> has no tectonic snapshot yet, and Terrain needs one. …` | Placing the land would also build Tectonics. Answer yes, or pass `-y`. |

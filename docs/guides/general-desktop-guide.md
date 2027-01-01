---
tags:
title: general-desktop-guide
cover:
draft: false
updated: 2027-01-02T00:30:00
ai-written: true
---

## Guide

shamash builds a world from physics: stars, planets and moons in a world file, and from them maps that are painted in Inkscape or Photoshop, analysed in QGIS and rendered in Blender. The desktop app drives it while those programs stay open beside it.

### The top bar

- The logo menu holds projects, save, settings, build, docs and About.
- The solar system, its bodies and the system lenses follow.
- **History** lists this session's parameter changes.
- The **Epoch** is the moment being looked at; see [[snapshots|Snapshots]].
- **Export** holds the table, the map products and a video of the plates; see [[export|Export]].
- The Log and docs buttons come next, then the switch between **Σ** (parameters) and **φ** (maps).
- Hovering a field, a value or an ⓘ shows what it is, its unit and its range.

### 1. A folder and a world

- With no project open, the window shows the welcome screen; the Earth template and the planet presets are described in the [[quickstart|Quickstart]].
- **New project…** asks for an empty folder, names for the galaxy, solar system, planet and moon, and the map width. The Milky Way, Sol, Earth and the Moon are written under those names as an editable `world.yml`. The planet is generated with the seed world's settings, and nothing is built yet.
- The project opens in Σ on its star; the switch to φ appears once the project exists.
- **Open project…** opens a folder that holds a `world.yml`.
- **Get started…** opens this guide.
- **Close world** in the logo menu returns to the welcome screen and asks first when there are unsaved changes.
- The world is saved to `world.yml` a second after each change, or at once with **ctrl+s** or **Save** in the logo menu.

### 2. Σ: the objects

- A body is picked in the top bar; hovering it unfolds its objects (magnetosphere, atmosphere, tectonics, biosphere).
- The column on the left switches between the body's objects and its lenses, and **+** adds the objects that are missing.
- Each object has a drawing and a panel. The cards on the left are inputs, the cards on the right are derived from them, and both update while you type or drag.
- The pins in a drawing are inputs too: drag one and the pin moves as far as the pointer does. Hold **shift** for movement ten times finer. The knobs in φ turn the same way.
- Values are changed with a slider, a handle in the drawing, or ‹ ›; a precise value can be typed, also in the numbers beside the small drawings.
- A star's age is read-only while snapshots exist: it is the newest snapshot's.
- The name and description are edited in the panel's header. **Remove** deletes the object and, after confirmation, everything that depends on it.
- The **+** at the end of the bodies adds a planet, a moon or, once the star has a gas giant (at least 10 Earth masses), its asteroid belt.
- The asteroid belt is a body of its own. It is drawn between the giant's 4:1 and 2:1 resonances, lists its asteroids and the star's comets, and adds either; an asteroid outside the belt's edges is marked.
- The system lenses at the top right show the whole system: the solar system with its zones and belts, the matrix of every value (saved as CSV, YAML or PDF from Export), the stellar neighborhood and the galaxy.

### 3. Maps

- A new project gets its maps at once: one `map.yml` and Inkscape template per body, moons included.
- A folder that holds only a `world.yml` offers **Start maps** in φ.

### 4. Plates

- In φ, **Tectonics** comes first. The first switch to φ shows the planet's Tectonics; later switches return to the layer last open.
- The hammer at the left of the bar under the map generates the starting plates, their motion and continents from the planet's Tectonics, following the convection wells placed on the map.
- Plates can also be drawn by hand in `tectonics/temp/plates.gpkg`.
- The timeline plays the reconstruction from snapshot to snapshot. **+** beside play plans the next snapshot after the latest, and **Apply** beside the hammer computes it.
- Terrain, climate, erosion, rivers, sand seas, cities and the texture are all derived from the plates.

### 5. The layers

- The stack on the left of φ holds the layers in build order: Tectonics, Terrain, Climate, Hydrology, Deserts, Networks, Texture and Painted.
- Each layer's settings are in the panel and its lenses under the map; hovering a lens button shows what it displays.
- The hammer at the left of the lenses builds the layer for the snapshot under the playhead.
- A layer not built yet shows a preview at a coarse resolution.
- A click on the map shows the values at that point with a climate diagram; × or Escape closes the card.
- The **Build** card shows what the last build left: how far the climate still moved, cities without a place, rock eroded and deposited.
- Erosion is part of Terrain: its settings are a card there and its duration a band on the timeline.
- Terrain has two hammers: **DEM** builds the terrain, **E** erodes it once the snapshot's terrain and climate are built and the duration is above 0. The dashed height lens shows the terrain before erosion.
- On Terrain, **fresh** chooses whether a build in an area reworks the existing topography or makes a new one; **clip** keeps a new one to the area, with sea level everywhere else.

### 6. Build everything

- **Build…** in the logo menu runs every step in order:
  - tectonics, terrain, climate, erosion, rivers, sand seas, cities and roads, and the texture
  - the PNG export from Inkscape or Photoshop and its georeferencing
  - the QGIS projects and the Blender scene
- The bar over the map and the Log show the running step (e.g. step 4 of 15) and the progress inside it: Myr of crust moved or ranges grown, orbits of the climate, steps of erosion, or the stage of the rest.
- While a build runs, the map is locked.
- **Assemble** in φ's panel builds and opens the QGIS project, the Blender scene, or the Inkscape or Photoshop painting on their own. A program already open shows the old state until it is reopened.

### Cities, objects and lights

- Networks places the cities: their sizes follow Zipf's rule, their places how well the land would feed them.
- Roads and sea lanes are routed between the cities.
- Other objects are placed from recipes in `map.yml`, under `objects`:

```yaml
objects:
  mines: {count: 30, spacing: 150, weights: {steep: 1, high: 1, city: 0.3}}
```

- A recipe weighs factors from 0 to 1: fertile, flat, steep, high, low, river, coast, lake, arid and city (near the cities). A negative weight means "avoid".
- `spacing` keeps objects of one kind at least that many km apart.
- City lights glow on the night side: they go into the night channel, and from there into the export and the Blender scene.

### Indicators

- **Layer dots**: orange built, black stale, hollow not built yet, grey off or blocked (hover for the reason), half orange a preview.
- **unsaved**: the world in the window differs from `world.yml`.
- **History** (the clock button before the Log) lists the parameter changes of this session, newest first, with old and new values. One drag is one change, also when it sets two values. If a planet always shows its star the same face, a change of its orbit or star lists the planet's new rotation period in the same entry. A click on a change returns the world to before it. **ctrl+z** and **ctrl+shift+z** undo and redo, also as Undo and Redo in the logo menu. Maps are not part of the history.
- **Log** (the button beside the docs) lists every notification and everything a build reports, in time order. Lines with `!` are warnings and red lines are errors; **All**, **Warnings** and **Errors** filter them.
- Failures also show at the bottom right for 7 seconds, other news for 4. After a build, a green or red dot on the Log button shows how it ended until the Log is opened.

### Programs

- Inkscape, QGIS and Blender are found in their install folders or on `PATH`; `INKSCAPE`, `QGIS_PYTHON` and `BLENDER` point to others.
- An SVG must be closed in Inkscape before a step that rewrites it; otherwise Inkscape saves its old copy over the new one.

## Sources
The models cite these at the point of use:

- Barnes, Lehman & Mulla 2014, Priority-Flood: https://doi.org/10.1016/j.cageo.2013.04.024
- Cordonnier, Bovy & Braun 2019, the passes between basins: https://doi.org/10.5194/esurf-7-549-2019
- Barnes, Callaghan & Wickert 2021, Fill-Spill-Merge: https://doi.org/10.5194/esurf-9-105-2021
- O'Callaghan & Mark 1984, D8 flow: https://doi.org/10.1016/S0734-189X(84)80011-0
- Fairfield & Leymarie 1991, Rho8: https://doi.org/10.1029/90WR02658
- Strahler 1957, stream order: https://doi.org/10.1029/TR038i006p00913
- Zhang et al. 2004, the Fu/Budyko curve: https://doi.org/10.1029/2003WR002710
- Braun & Willett 2013, implicit stream power: https://doi.org/10.1016/j.geomorph.2012.10.008
- Yuan et al. 2019, erosion with deposition: https://doi.org/10.1029/2018JF004867
- Davy & Lague 2009, fluvial transport: https://doi.org/10.1029/2008JF001146
- Hergarten 2021, glacial erosion: https://doi.org/10.5194/esurf-9-937-2021
- North, Cahalan & Coakley 1981, energy balance climate: https://doi.org/10.1029/RG019i001p00091
- Held & Hou 1980, the Hadley cell: https://doi.org/10.1175/1520-0469(1980)037%3C0515:NASCIA%3E2.0.CO;2
- Hwang & Frierson 2010, moist transport: https://doi.org/10.1029/2010GL045440
- Alduchov & Eskridge 1996, the Magnus formula: https://doi.org/10.1175/1520-0450(1996)035%3C0601:IMFAOS%3E2.0.CO;2
- Williams & Kasting 1997, climate on other worlds: https://doi.org/10.1006/icar.1997.5759
- Stommel 1948, wind-driven ocean gyres: https://doi.org/10.1029/TR029i002p00202
- Kottek et al. 2006, Köppen-Geiger: https://doi.org/10.1127/0941-2948/2006/0130
- Beck et al. 2018, the Köppen-Geiger legend: https://doi.org/10.1038/sdata.2018.214
- Stein & Stein 1992, seafloor depth: https://doi.org/10.1038/359123a0
- Moresi & Solomatov 1998, plate regimes: https://doi.org/10.1046/j.1365-246X.1998.00521.x
- McDonough & Sun 1995, radiogenic abundance: https://doi.org/10.1016/0009-2541(94)00140-4
- Bird 2003, plate sizes: https://doi.org/10.1029/2001GC000252
- Gurnis 1988, continents over downwellings: https://doi.org/10.1038/332695a0
- Perlin 2002, gradient noise: https://doi.org/10.1145/566654.566636
- Kiang et al. 2007, plant colour: https://doi.org/10.1089/ast.2006.0108
- Rubin & Hunter 1987, dune crests: https://doi.org/10.1126/science.237.4812.276
- Fryberger & Dean 1979, dune forms and wind regime: https://pubs.usgs.gov/pp/1052/report.pdf
- Ramankutty et al. 2002, cultivable land: https://doi.org/10.1046/j.1466-822x.2002.00294.x
- Gabaix 1999, Zipf's law for cities: https://doi.org/10.1162/003355399556133
- Zipf 1946, the P1 P2 / D hypothesis: https://doi.org/10.2307/2087063
- Althöfer et al. 1993, roads without detours: https://doi.org/10.1007/BF02189308
- Dijkstra 1959, shortest paths: https://doi.org/10.1007/BF01386390
- Tobler 1993, the hiking function: https://escholarship.org/uc/item/05r820mz

---
tags:
title: general-guide
cover:
draft:
updated: 2026-12-11T19:36:42
---
## Guide

shamash builds a world from physics: stars, planets and moons in a world file, and from them maps you paint in Inkscape or Photoshop, analyse in QGIS and render in Blender. This window drives it while those programs stay open beside it.

The top bar holds everything: the logo menu (projects, save, settings, build, docs, About), the solar system you are in, its bodies, the system lenses, the History button, the **Epoch** (the moment you are looking at, see [[concepts/snapshots|Snapshots]]), **Export** (the table, the map products, a video of the plates; see [[user-interface/export|Export]]), the Log and docs buttons and the switch between **Σ** (parameters) and **φ** (maps). Hover a field, a value or an ⓘ to see what it is, its unit and range.

### 1. A folder and a world
Without an open project the window starts on the welcome screen:

- **New project…**: choose an empty folder, then name the galaxy, solar system, planet and moon and set the map width; shamash writes the Milky Way, Sol, Earth and the Moon under your names as an editable `world.yml` and starts the maps of the planet and its moon from Earth's and the Moon's real elevation. The project opens in Σ on its star; the switch to φ appears once the project is created
- **Open project…**: a folder that holds a `world.yml`
- **Get started…**: this guide

**Close world** in the logo menu returns to the welcome screen; with unsaved changes it asks whether to save them first.

The world is saved as `world.yml` in the folder a second after each change, or at once with **ctrl+s** or **Save** in the logo menu.

### 2. Σ: the objects
Pick a body in the top bar; hovering it unfolds its objects (magnetosphere, atmosphere, tectonics, biosphere). The column on the left switches between its objects and its lenses, and **+** adds the objects that are missing. Each object has a drawing and a panel: the cards on the left are what you set, the cards on the right what follows from it, and both update as you type. Drag a slider, a handle in the drawing, or step a value with ‹ ›; a precise value is still typed. The name and description are edited in the panel's header. **Remove** deletes the object, and with confirmation everything that hangs off it.

The **+** at the end of the bodies adds a planet, a moon or, once the star has a gas giant (a planet of at least 10 Earth masses), its asteroid belt. The belt is a body of its own: its page draws it between the giant's 4:1 and 2:1 resonances, lists its asteroids and the star's comets, and adds either; an asteroid outside the belt's edges is marked.

The system lenses at the top right show the whole system: the solar system with its zones and belts, the matrix of every value (saved as CSV, YAML or PDF from Export), the stellar neighborhood and the galaxy.

### 3. Maps
A new project starts its maps at once. A folder that holds only a `world.yml` offers **Start maps** in φ: one `map.yml` and Inkscape template per body, its moons included.

### 4. Plates
In φ, **Tectonics** comes first: the first switch to φ after opening shamash shows the planet's Tectonics, later switches the layer you left. Its hammer, at the left of the bar under the map, creates the starting plates, their motion and continents from the planet's Tectonics, following the convection wells you place on the map; or draw the plates yourself in `tectonics/temp/plates.gpkg`. The timeline plays the reconstruction from snapshot to snapshot; **+** beside play plans the next snapshot after the latest, and **Apply** beside the hammer computes it. Terrain, climate, erosion, rivers, sand seas, cities and the texture all start from the plates.

### 5. The layers
The stack on the left of φ holds the layers in build order: Tectonics, Terrain, Climate, Hydrology, Deserts, Networks, Texture and Painted. Erosion is part of Terrain: its settings are a card there, its duration a band on the timeline, and Terrain has two hammers: **DEM** builds the terrain, **E** erodes it once the snapshot's terrain and climate are built (the duration must be above 0); the dashed height lens shows the terrain before erosion. Each layer's settings are in the panel and its lenses under the map; hover a lens button to see what it shows. The hammer at the left of the lenses builds the layer for the snapshot under the playhead. A layer that is not built yet shows a preview at a coarse resolution. On Terrain, **fresh** chooses whether a build in an area works on the existing topography or makes a new one, which **clip** keeps to the area with sea level everywhere else.

### 6. Build everything
**Build…** in the logo menu runs every step in order. The bar over the map and the Log show which step is running (step 4 of 15) and how far it is inside the step: the Myr of crust moved or ranges grown, the orbits of the climate, the steps of erosion, or the stage of the rest. While a build runs, the map is locked:

- the tectonics, terrain, climate, erosion, rivers, sand seas, cities and roads, and the texture
- the PNG export from Inkscape or Photoshop and its georeferencing
- the QGIS projects and the Blender scene

**Assemble** in φ's panel builds and opens the QGIS project, the Blender scene, and the Inkscape or Photoshop painting on their own. A program already open shows the old state until you reopen it.

### Cities, objects and lights
Networks places the cities (sizes by Zipf's rule, places by how well the land would feed them), routes roads and sea lanes between them, and places other objects from recipes in `map.yml`, under `objects`:

```yaml
objects:
  mines: {count: 30, spacing: 150, weights: {steep: 1, high: 1, city: 0.3}}
```

A recipe weighs factors from 0 to 1: fertile, flat, steep, high, low, river, coast, lake, arid and city (near the cities). A negative weight means "avoid". `spacing` keeps objects of one kind that many km apart. Cities also glow on the night side: their lights go into the night channel, and from there into the export and the Blender scene.

### Indicators
- **the layer dots**: orange built, black stale, hollow not built yet, grey off or blocked (hover for the reason), half orange a preview.
- **unsaved**: the world in the window differs from `world.yml`.
- **History** (the clock button before the Log): the parameter changes of this session, newest first, with their old and new values. A click on a change takes the world back to before it; **ctrl+z** undoes the last change and **ctrl+shift+z** redoes it, also as Undo and Redo in the logo menu. Maps are not part of it.
- **Log** (the button beside the docs): every notification and everything a build reports, in time order. Lines with `!` are warnings, red lines are errors; **All**, **Warnings** and **Errors** choose what it shows. Failures also show at the bottom right for 7 seconds, other news for 4. After a build a dot on the Log button says how it ended, green or red, until the Log is opened.

### Programs
shamash finds Inkscape, QGIS and Blender in their install folders or on your PATH. `INKSCAPE`, `QGIS_PYTHON` and `BLENDER` point it at others. Close an SVG in Inkscape before a step that rewrites it: Inkscape would otherwise save its old copy over the new one.

## Sources
The models cite these at the point of use:

- Barnes, Lehman & Mulla 2014, Priority-Flood: https://doi.org/10.1016/j.cageo.2013.04.024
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
- Dijkstra 1959, shortest paths: https://doi.org/10.1007/BF01386390
- Tobler 1993, the hiking function: https://escholarship.org/uc/item/05r820mz

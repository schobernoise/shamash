## Guide

shamash builds a world from physics: stars, planets and moons in a world file, and from them maps you paint in Inkscape, analyse in QGIS and render in Blender. This window drives it while those programs stay open beside it.

The keys along the bottom open the pages: **Esc** home, **F2**–**F10** the nine pages from Generate World Map to About. Each key shows its page's state (✓ built, ~ stale, · ready, ! blocked, - off), and the inverted one is where to go next. Hover or focus any field, setting or key and the log panel shows what it is, its unit and range, and where it is stored; **F1** opens the field's documentation page.

### 1. A folder and a world
Choose a folder on the home page. An empty folder offers **new world**:

- **New World Wizard**: one page for a star, a planet with its atmosphere and tectonics, and as many moons as you add, every field starting from Sol, Earth and the Moon. Each section shows ✓ or why it stops, and nothing is written until **create world**, which then maps the planet and generates its plates
- **empty**: nothing at all, built up in the Object Manager
- **sample Earth**: Sol, Earth and the Moon, as an editable copy
- **existing world file**: copied in

The world is saved as `world.yml` in the folder.

### 2. Object Manager
Pick an object to edit its fields; computed values update as you type. The strip at the top follows the selection: the star system for a star or planet, the planet's moons with their stable zone for a moon or its orbit, and the sky from the ground (star and moons at their real size) for an atmosphere or biosphere. Click the strip to see the planet's cycles instead: a wave for the day, the year, and each moon's month and tide, counted against the year (or against the month of the moon you selected); click again to go back. The bar under a field shows where its value sits among real bodies, and you can drag it, or click it and use the arrow keys (Shift for bigger steps), instead of typing; a precise value or one outside the bar is still typed. **add object…** creates a new one (a star first, then planets, moons, atmospheres and other companions). **add child…** creates one hanging off the selected object. **delete…** removes it, and with confirmation everything that hangs off it.

### 3. Map a body
Once the world has a planet or moon, **map a body** starts the map project in the same folder: one `map.yml` and Inkscape template per body (its moons come along) and the build scripts.

### 4. Plates
On **Simulate Tectonics**, **generate plate layout** creates phase-1 plates, their motion and continents from the planet's Tectonics; or draw them yourself in the QGIS project's phase-1 `plates.gpkg`. Terrain, climate, erosion, rivers, sand seas and cities all start from the plates: without them, build everything only runs the export, QGIS and Blender.

### 5. Generate World Map
**build everything** runs every step in order, with the progress bar showing which step is running:

- the tectonics, terrain, climate, erosion, rivers, sand seas, cities and roads
- the PNG export from Inkscape and its georeferencing
- the QGIS projects and the Blender scene

The last part keeps itself up to date: after every step you run, every edit in the Object Manager, and every time a map.svg or world.yml is saved outside the window, shamash redraws its layers, exports what changed, and rebuilds the QGIS projects and the Blender scene by itself. Only the simulations wait for their buttons.

### 6. The steps on their own
Simulate Tectonics, Shape Topography, Simulate Climate Zones, Erosion, Rivers & Deserts and Draw Networks each run one part, in the order they depend on each other. On Shape Topography, **fresh** chooses whether a build in an area works on the existing topography or makes a new one, which **clip** keeps to the area with sea level everywhere else. After every step, shamash redraws its layers in the SVGs and rebuilds the QGIS projects. A program already open shows the old state until you reopen it: the home page marks its card "▲ reopen".

### Cities, objects and lights
Draw Networks places the cities (sizes by Zipf's rule, places by how well the land would feed them), routes roads and sea lanes between them, and places other objects from recipes in `map.yml`, under `bodies.<id>.objects`:

```yaml
objects:
  mines: {count: 30, spacing: 150, weights: {steep: 1, high: 1, city: 0.3}}
```

A recipe weighs factors from 0 to 1: fertile, flat, steep, high, low, river, coast, lake, arid and city (near the cities). A negative weight means "avoid". `spacing` keeps objects of one kind that many km apart. Cities also glow on the night side: their lights go into the night channel, and from there into the export and the Blender scene.

### Indicators
- **~ world changed**: the layers were not drawn from this `world.yml` yet. They are redrawn by themselves.
- **~ drawings not exported**: an SVG is newer than its PNGs. The export runs by itself.
- **log**: everything shamash reports. Lines with `!` are warnings, inverted lines are errors.

### Programs
shamash finds Inkscape, QGIS and Blender in their install folders or on your PATH. `INKSCAPE`, `QGIS_PYTHON` and `BLENDER` point it at others. Close an SVG in Inkscape before a step that rewrites it: Inkscape would otherwise save its old copy over the new one.

### Updates
**check for updates** on this page asks Codeberg for the latest release; shamash never goes online otherwise. **update to …** downloads `shamash` and `shamash-gui`, checks both against the release's checksums and replaces them where they are. Restart the window afterwards. From a terminal, `shamash self-update` does the same (`--check` only asks). A copy installed by a package manager is updated through that instead.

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

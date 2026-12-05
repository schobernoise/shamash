# CLI Guide

This tutorial builds one planet end to end with the `shamash` command line. shamash generates or reads its tectonic plates and turns them into mountains, ocean floor, a climate, rivers, deserts and cities. You paint the surface over that, and get:

- an **Inkscape** template per body, where you paint (or a **Photoshop** document, see step 9);
- a **QGIS** project per body, on that body's own coordinate reference system, with every step as a layer group;
- a **Blender** file of the solar system, the planet and its moons, lit by its star and animated.

The desktop app (`desktop/` in this repository) drives the same steps with buttons and previews; everything here is what it runs underneath.

```
world.yml ─> map init ─> map plates (or draw in QGIS) ─> map tectonics ─> map terrain ─> map climate
                                                                              │
             map erosion ─> map hydrology ─> map deserts ─> map networks ─> map texture
                                                                              │
             Inkscape: paint over the texture and the DEM <───────────────────┘
                     │
                  map build --layers ─> map.png and channels ─> QGIS projects, Blender scene
```

shamash never runs Inkscape, QGIS or Blender for you unless you ask: it writes data and a small script for each application. `shamash map build` runs the whole chain, those scripts included, in one go; the steps below show what it does, one at a time.

## What you need

| | Verified with | Notes |
|---|---|---|
| shamash-core | 2026.11.0 | brings naturedynamics and shamash-orogen (plates, terrain, climate, rivers, deserts, cities) |
| QGIS | 4.4.0 | with its Python bindings, to draw plates and areas and to look at the results |
| Inkscape | 1.4.4 | to paint and export |
| Blender | 5.3 | **5.0 or newer**, for the 3D scene |
| GDAL | 3.13 | optional, for checking georeferencing with `gdalinfo` |

`map build` finds Inkscape, QGIS's Python and Blender on `PATH`, or where `INKSCAPE`, `QGIS_PYTHON` and `BLENDER` point.

## 0. See it working first

Without a world file, `map init` starts from the seed world and real data: NASA's Blue Marble for March, NOAA's ETOPO elevations, NASA's night lights and clouds, Natural Earth's lakes and NASA's Moon kit (about 18 MB, downloaded once and cached). One command then builds everything:

```bash
shamash map init earth earth-sample
cd earth-sample
shamash map build
blender blender/scene.blend
```

`ATTRIBUTION.md` credits each source. No plates exist yet, so `map build` skips tectonics, terrain, climate and everything after them with a warning each; the export, QGIS and Blender still work, on the real Earth's pictures. For your own world, start at step 1.

## 1. A world

```bash
shamash new my-world.yml          # a copy of the seed world: Sol, Earth and the Moon
shamash -w my-world.yml -p        # everything it computes from that
```

Edit `my-world.yml` into your world: the star's mass and age, the planet's mass, density, distance, day length, atmosphere. `shamash -w my-world.yml` alone loads it and says nothing if it is valid, and names the field if it is not. Three verbs change it without editing YAML by hand:

```bash
shamash create Moon earth -w my-world.yml             # asks for what it needs
shamash set earth --set axial_tilt=23.4:deg -w my-world.yml
shamash delete earth_moon_1 -w my-world.yml
```

Four things matter most for what follows:

- **`axial_tilt`** of the planet: places the tropics and polar circles on the map, tilts the globe in Blender, and gives the climate its seasons. Without one, shamash warns and draws no circles, an upright globe and a climate without seasons.
- **The atmosphere**: its pressure and its water vapour, CO₂ and methane set the greenhouse effect, and with it the planet's temperature. The climate model keeps that global mean. `shamash solve earth --mean-temperature 15:C --free semi_major_axis -w my-world.yml` moves one input (`albedo_bond`, `mass` or `semi_major_axis`) until the planet reaches a temperature.
- **`albedo_bond`**: how much starlight the planet reflects (Earth 0.306).
- **A `Tectonics` companion** on the planet (the seed world's Earth has one): its mantle is what `map plates` breaks into plates. `shamash create Tectonics earth -w my-world.yml` adds one, with Earth's mantle as the default.

## 2. Start a map project

```bash
shamash map init earth earth-map -w my-world.yml
cd earth-map
```

`earth` is the planet's id in the world file. A project is a folder, and every map command from here on runs inside it, so it needs no directory argument:

```
earth-map/
  world.yml                the world, copied in: the project's own from now on
  earth/
    map.yml                this body's sizes, elevation range and every step's settings
    inkscape/map.svg       10000 x 5000 px, where you paint
  earth_moon_1/
    map.yml
    inkscape/map.svg       4096 x 2048 px, for each moon
```

`--width` and `--moon-width` set the long edge in pixels, `--major` and `--minor` the grid spacing in degrees (30° and 10°). Edit `world.yml` inside the project from now on; `-w` is refused in a project, since the project already has its world.

Every template is **equirectangular**: longitude −180° to +180° left to right, latitude +90° to −90° top to bottom, the same number of degrees per pixel both ways. Sphere UV mapping and GIS reprojection both expect that. The poles look stretched; QGIS shows them undistorted (step 11).

**Settings** live in each body's `map.yml`, one section per step (`tectonics`, `terrain`, `climate`, `erosion`, `hydrology`, `deserts`, `networks`, `texture`, plus `camera` and `observer` for Blender). Edit them by hand, or:

```bash
shamash map set --set terrain.resolution=0.5      # the planet's map.yml
shamash map set --body earth_moon_1 --set camera.distance=4
```

A refused value leaves the file as it was, and comments you wrote in it survive.

## 3. Tectonic plates

**Generate them:**

```bash
shamash map plates
```

This makes the starting plates, in `earth/tectonics/temp/`, from the planet's `Tectonics`: plates broken out of a mantle convection flow, each moving with its own direction, speed and spin, and continents gathered over the sinking mantle. On the seed world at 1°, it takes two seconds and gives 53 plates (16 large) and 16 continents on 29% of the surface. `tectonics: {seed, resolution}` in `map.yml` picks the layout and the grid it is computed on, in degrees, and `duration` and `step` the timeline in millions of years (200 and 10). `--overwrite` replaces an earlier generation or a drawing (kept as `plates.gpkg.bak`). A planet whose lithosphere is too strong to break, like Venus, gets one plate that stands still, and a warning.

**Or draw them**, or edit the generated ones. Build the QGIS project (step 11) and open `earth/qgis/earth.qgz`. The group **tectonics temp / drawn** has two layers in `earth/tectonics/temp/plates.gpkg`, on the planet's own latitude and longitude:

| Layer | Draw | Fields |
|---|---|---|
| **plates** | polygons that together cover the globe, without gaps or overlaps | `name`; `plate_id` if you want to choose it; the motion as `direction` (degrees clockwise from north), `speed` (mm/yr) and `spin` (degrees per Myr, anticlockwise seen from above), all at the plate's centre. Empty means the plate stands still |
| **continents** | polygons of continental crust, anywhere: they ride on the plates they lie on | `name` |

QGIS labels every moving plate with its motion. The drawing is the planet `duration` Myr ago; each plate's motion carries it to the present. Generated plates also have a hidden **generated** group beside it, holding what `map plates` made, for comparison.

Use snapping (*Project → Snapping Options*, snap to vertices and segments) so neighbouring plates share their edges. Small slivers where they don't meet exactly are fixed for you; larger gaps and overlaps are listed when you reconstruct.

**Across the seam and over the poles.** QGIS cannot pan past ±180°. To draw a plate across it, switch the canvas CRS (bottom right) to *Earth - Sphere / Ocentric / Equirectangular, clon = 180*, where the seam is in the middle of the map; for a polar plate, to *North Polar* or *South Polar*. All are in the user-defined list. shamash reads every edge the short way round, so **no single edge may be wider than 180° of longitude**; add a vertex in the middle of a long one.

Save the edits (the pencil icon).

## 4. Reconstruct

```bash
shamash map tectonics
```

Each plate's motion becomes a rotation about an Euler pole. The plates are turned step by step, and the continents are carried along. The report says how well the plates tile the globe:

```
slivers along shared edges resolved: 0.00% of the surface where plates overlapped, 0.00% where none reached
as drawn (200 Ma) the plates overlap on 0.00% of the surface and leave 0.00% uncovered
at 0 Ma the plates overlap on 32.83% of the surface and leave 32.78% uncovered
```

As drawn, both should be 0%. If not, the lines below the report name each overlap or gap, its plates and their feature ids, and where it is. A large overlap is usually an edge wider than 180°. At 0 Ma, plates that converged overlap and plates that diverged leave gaps, by the same area. That is the tectonics. The reconstruction renames `temp` after the snapshot it makes: the body and its star's age in years at its end, `earth-4800000000` for 200 Myr on a star of 4.6 Gyr, and the star's `current_age` in `world.yml` moves to that age. Rebuild the QGIS project, and the group **tectonics earth-4800000000 / reconstructed** has the plates and continents every 10 Myr. To look at it in GPlates instead, open the files `map tectonics` names at the end of its output.

**Snapshots.** A world's history can come in chapters: a supercontinent, then its breakup. Each chapter ends in a snapshot of the planet.

```bash
shamash map next-snapshot
```

This starts a new `temp` from the latest snapshot's present, with overlaps resolved, gaps closed along mid-ocean ridges and collided continents merged, every plate still moving as it did. Change the plates' motion in QGIS and run `map tectonics` again: it becomes the next snapshot, `earth-4950000000` after 150 Myr. Change `tectonics.duration` before reconstructing to give it its own length; reconstructing the latest snapshot again with another duration renames it and everything built for it. Only the latest snapshot is editable.

The star's age follows the snapshots: `map tectonics` refuses when `current_age` was changed by hand, and when a snapshot would end before one another body of the same star already reached. Everything from step 5 on is built per snapshot, into `earth/<step>/earth-4800000000/`. By default that is the latest snapshot; `--snapshot earth-4800000000` on any later step builds for that one instead. Building a step again for the same snapshot replaces it.

## 5. Terrain

```bash
shamash map terrain
```

shamash-orogen turns the reconstruction into a global elevation map, `earth/terrain/earth-4800000000/dem.png`, at 0.1° per pixel by default (`terrain.resolution`; 0.5° takes seconds, 0.1° about five minutes). It contains:

- ocean floor from the age of the crust: shallow at the ridges, deep where it is old;
- mountain ranges and plateaus where continents collided;
- trenches and volcanic arcs where ocean crust dives under a plate;
- rifts where plates pulled apart;
- fractal detail, rougher in the mountains, and relief scaled to the planet's gravity.

A snapshot starts geologically fresh: the terrain is built from its present alone, so a snapshot whose plates stood still comes out nearly flat. In Inkscape the DEM is at the bottom of the **height** layer, under anything you paint there.

Two settings change where the land is. `terrain.continents: 1` takes the land from your own drawing in `earth/continents.gpkg` (a layer at the top of QGIS) instead of the reconstruction, while the mountains still rise where the plates converge. `terrain.seed` rolls different detail.

## 6. Climate

```bash
shamash map climate
```

shamash-orogen's climate model runs on the DEM and the world, in under a minute on a 1° grid (`climate.resolution`):

1. It takes the star's light over the planet's year, season by season.
2. It warms land and sea at their own pace and spreads heat towards the poles, moister air carrying more.
3. The winds drive ocean gyres: warm currents run poleward along the western side of each ocean (a Gulf Stream, a Kuroshio), cold water wells up along coasts where the wind pushes the sea offshore, which makes the coastal deserts.
4. Ice and snow brighten the albedo.
5. It works out Hadley cells from how fast the planet turns, and the rain belts and winds they bring.
6. It classifies every land cell by Köppen–Geiger.

It writes grids and pictures into `earth/climate/earth-4800000000/`: the Köppen classes, mean, warmest and coldest temperature, precipitation, sea ice, the surface winds at both solstices and the ocean currents. The global mean is the planet's own surface temperature at sea level, so a world that is temperate in the world file stays temperate here.

It is a worldbuilding model, quick enough to rerun after every change, not a weather simulation. On Earth it gets 65% of land in the right main class (tropical, dry, temperate, cold, polar). It is weakest on monsoons and on Arctic summers, which come out too cold. A planet without `axial_tilt` gets no seasons. "the climate did not settle" means it stopped after 60 orbits while still changing by a fraction of a degree; the result is usable.

## 7. Erosion, rivers, deserts and cities

```bash
shamash map erosion
shamash map hydrology
shamash map deserts
shamash map networks
```

Each reads what the steps before it made:

- **Erosion** carves the terrain by rivers and glaciers over `erosion.duration` Myr (2 in a new project; 0 turns it off) and deposits the sediment. It writes an eroded DEM, which everything after it reads, and then **builds the climate again** on the eroded relief.
- **Hydrology** routes the water: rivers with their discharge and Strahler order, lakes, terminal lakes and salt flats. `hydrology.river_discharge` (m³/s) is how big a stream must be to count as a river. The rivers and lakes go into the **water** channel.
- **Deserts** finds the sand seas on the arid land and the dunes its winds would build, drawn on a locked guide layer.
- **Networks** places `networks.cities` cities by how well their land would feed them, sizes them by Zipf's law from `networks.largest`, and connects them with highways, roads, tracks and sea lanes. Their lights go into the **night** channel. Cities you put in `earth/networks/cities.gpkg` (with a `name` and a `population`) are kept where they are.

**Areas.** Draw polygons in `earth/areas.gpkg` (the **areas** layer at the top of QGIS, labelled with its feature id), and terrain, erosion, hydrology, deserts and networks can work inside one of them only, leaving everything outside as it was:

```bash
shamash map terrain --area 2                 # this run only, inside feature 2
shamash map set --set hydrology.area=2       # every run, until set back to 0
```

Rerun the later steps for an area whose terrain changed: an area run only replaces its own layer.

## 8. Texture

```bash
shamash map texture
```

The texture colours the whole planet from its climate, height and water, with noise and hillshading: sand in the deserts, green forest belts, rock and ice on the high and polar land, pale shelves and dark deep sea. It is a starting point, not science. `texture: {seed, noise, shading, azimuth, saturation}` tunes it. It becomes the bottom layer of the painting, so whatever you don't paint over shows the texture.

## 9. Paint in Inkscape

Open `earth/inkscape/map.svg`. The Layers panel (Ctrl+Shift+L) shows, bottom to top:

| Layer | Who owns it | What it is for |
|---|---|---|
| **shamash: texture** | shamash, locked | the texture from step 8, the base of the painting |
| **surface** | you | the colours of the ground: land, sea, ice, deserts. Add as many layers of your own as you like |
| **height** | you, hidden | elevation as grey, with the DEM at the bottom |
| **water** | you, hidden | lakes and rivers, in any colour; only *where* matters. The generated ones are at the bottom |
| **night** | you, hidden | city lights, in the colour they should glow, over the generated ones |
| **clouds** | you, hidden | clouds, usually white; transparency counts |
| **shamash: grid** | shamash, locked | graticule, tropics and polar circles, auroral ovals |
| **shamash: orbits** | shamash, locked | where each moon stands overhead over the Blender loop |
| **shamash: tectonics** | shamash, locked | the plates and continents at the present, to paint coastlines along |
| **shamash: deserts** | shamash, locked | sand seas and dune crests |
| **shamash: networks** | shamash, locked | cities, highways, roads, tracks and sea lanes |

The channel layers start hidden so they don't cover your surface; show the one you're working on. They export separately either way. **shamash's layers are locked** and every step that draws them replaces them; hide them if they're in the way, and hiding survives. The guide layers (grid, orbits, tectonics, deserts, networks) never reach the export; the texture does.

**Height** is grey from black to white over the body's elevation range in `map.yml`, by default −11200 m to +9200 m, 80 m per grey step:

| grey | elevation |
|---|---|
| `#000000` | −11200 m |
| `#8C8C8C` | **0 m, sea level**, and what unpainted ground exports as |
| `#FFFFFF` | +9200 m |

Paint over the DEM to change it: lighter is higher. **Height is also where the oceans are**: on a body with `ocean: true` in `map.yml` (by default every body with an atmosphere), everything at or below sea level is sea. Inkscape renders at 8 bits, so heights come in 80 m steps whatever you paint with. To change the range, edit `elevation:` in `map.yml` and run `shamash map refresh`.

Save and close the SVG in Inkscape before a step that redraws it: Inkscape doesn't notice a file changing under it, and saving afterwards would overwrite shamash's change. `map.svg.bak` beside it holds the version from before.

**Photoshop instead.** With `painter: photoshop` in a body's `map.yml`, `shamash map refresh` writes `earth/photoshop/map.psd` with the same layers (texture, height, water, night, clouds and a grid, shamash's named "… (shamash)"), and the export reads it instead of the SVG. Your own layers are never touched. It is verified with GIMP and Krita, not yet with Photoshop itself.

## 10. Export and georeference

```bash
shamash map build --steps export georeference
```

The export runs Inkscape once per body whose drawing is newer than its PNGs, and writes into `earth/`: `map.png` (everything you painted, the texture included, without shamash's guide layers and the channels), `height.png` (16-bit grey, unpainted ground at sea level) and `water.png`, `night.png`, `clouds.png`. It hides and shows layers in Inkscape's memory only; your SVG is not changed. Don't use Inkscape's Export dialog: it includes the grid and exports unpainted height as white, the *highest* elevation.

`georeference` writes two small files beside each PNG that GDAL and QGIS read: `map.pgw`, where the image lies on the body's sphere, and `map.png.aux.xml`, its coordinate reference system, and for `height.png` the scale from grey to metres. To check:

```bash
gdalinfo earth/map.png        # corners at 180°W/90°N and 180°E/90°S
```

## 11. QGIS

```bash
shamash map qgis
QT_QPA_PLATFORM=offscreen python3 earth/qgis/build_project.py --overwrite
```

The second line needs QGIS's Python: on Arch the system `python3`, elsewhere the one bundled with QGIS (set `QGIS_PYTHON` for `map build`). From QGIS's Python console: `p = "/abs/path/earth/qgis/build_project.py"; exec(open(p).read(), {"__file__": p})`.

Each body gets its own project, `earth/qgis/earth.qgz` and one per moon: a planet and its moon are different spheres. Each has the body's `map.png` as a basemap on its own CRS, and a group per step: tectonics (drawn, generated, reconstructed, convection), terrain, climate, erosion, hydrology, deserts and networks. At the top are the layers you draw in: areas, continents and fixed cities. They and your plates live in GeoPackages, not in the `.qgz`, so rebuilding never loses them. Layers shamash wrote reload by themselves every 5 seconds, so a rebuilt step shows in an open QGIS; a new group needs the project reopened. Every projection shamash knows is saved as a user-defined CRS in your QGIS profile: geographic, equirectangular (seam at 180° or at 0°), north and south polar, sinusoidal, Mollweide and transverse Mercator.

## 12. Blender

```bash
shamash map blender
blender -b --python-exit-code 1 -P blender/build_scene.py -- --overwrite
blender blender/scene.blend
```

**Keep `--python-exit-code 1`**: without it Blender reports success even when the script fails.

`scene.blend` holds several scenes; pick one in the scene selector at the top:

- **solar system Sol** (one per star, the one the file opens on): the orbits, the habitable zone in green, the frost line, the asteroid and Kuiper belts when there is a gas giant, and a label on every planet. Distances are compressed (their square root) and the planets enlarged, so it fits a screen.
- **The planet and its moons**, at true scale, one Blender unit per planet radius, at the planet's vernal equinox. The star has its real colour, angular size and brightness, with exposure adapted the way an eye would, so a world around a dim red star looks as bright as Earth, only redder. The surface is `map.png` over a grey of the albedo, with height as relief, glossy oceans below sea level, city lights on the night side, clouds 10 km up and an atmosphere glowing at the limb in its computed sky colour. 240 frames at 24 fps cover one orbit of the outermost moon. Cameras: *close*, *wide*, and one *locked* to each body, placed by `camera: {lat, lon, distance}` in its `map.yml`.
- **observer on Earth** (one per body): someone standing there (`observer: {lat, lon, azimuth}` in `map.yml`) watching one of its days, with a physical sky. Render a moment with `blender -b blender/scene.blend -S "observer on Earth" -f 5431`.

The planet's scenes need exactly one mapped planet. Rebuilding `scene.blend` starts from scratch; keep your own Blender work in a separate `.blend` that links from it.

## 13. The loop: change something, see it everywhere

```bash
shamash map build                    # everything, in order
shamash map build --layers           # only the export, georeferencing, QGIS and Blender
shamash map build --steps terrain climate
```

`map build` runs tectonics, refresh, terrain, climate, erosion, hydrology, deserts, networks, the export (only where the drawing is newer than its PNGs), georeference, QGIS and Blender, announcing each as `[n/steps]`, and stops at the first that fails. It does not run `map plates`, which would replace your plates. It rebuilds the `.qgz` files and `scene.blend` from scratch.

| You changed | Run |
|---|---|
| a painted layer | `map build --layers`; Blender then needs *Image → Reload*, QGIS reloads by itself |
| plates or their motion | `map build` |
| a step's settings in `map.yml` | `map build --steps` with that step and the ones after it, or `map build` |
| the world (tilt, star, day length, a moon) | `map build` |
| shamash itself, after an update | `map build` |

**Previews.** `shamash map preview tectonics` (or `terrain`, `climate`, `hydrology`, `deserts`, `networks`, `texture`) runs that step and whatever it needs at a coarse resolution into a `preview/` folder, in seconds, without touching what is built.

**Taking it elsewhere.** `shamash map export qgis --to ~/out` copies a body's QGIS project with every file it names, so the folder opens on its own; `blender`, `inkscape`, `photoshop` and `png` work the same way. `--body`, `--snapshot` and `--overwrite` as usual.

## When something looks wrong

| Symptom | Cause |
|---|---|
| `map tectonics` lists a large overlap as drawn | an edge wider than 180° of longitude, read the short way round; add a vertex in its middle |
| `map tectonics` lists gaps "no plate" | the plates don't cover the globe there; snap the neighbours together |
| A step does nothing but warn | the step before it hasn't run: the warning names it |
| `map plates` warns about the world | the planet has no `Tectonics`, or lacks the core fields its mantle needs; the warning names them |
| The climate has no seasons | the planet has no `axial_tilt` in the world file |
| The terrain is nearly flat | the latest snapshot's plates stand still: give them a speed |
| Rivers run through the sea after an area run | the terrain changed in that area; rerun hydrology, deserts and networks for it |
| Height is at the maximum where you painted nothing | the PNG came from Inkscape's Export dialog, not `map build` |
| The grid shows on the Blender globe | same: export with `map build` |
| A moon is plain grey in Blender | nothing painted on it yet; paint, then `map build --layers` |
| QGIS puts the map in the wrong place | `map build --steps georeference` hasn't run since the export |
| `build_project.py` says "not georeferenced" | same |
| The Blender build "succeeded" but nothing changed | it refused to overwrite and `--python-exit-code 1` was missing |
| `georeference` says a `map.png` is blank | nothing painted outside shamash's layers and the channels, and no texture yet |
| `georeference` says a PNG is "not 2:1" | the drawing was exported instead of the page |
| `-w` is refused in a project | a project reads its own `world.yml`; edit that one |
| QGIS prints `ERROR 1: map.png, band 1: Failed to compute statistics` | QGIS looking at an empty map; harmless |
| Blender prints `No module named 'cattrs'` and `already registered` tracebacks, and the scene builds anyway | Blender's own extensions add-on is missing a dependency of the distribution's package (seen on Arch); not shamash's |
| QGIS treats a near-Earth-sized world as Earth | PROJ guesses the body from the radius; 6,330–6,423 km looks like Earth to it |

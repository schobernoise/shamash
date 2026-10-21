# Building a planet

This tutorial builds one planet end to end. You draw its tectonic plates, and shamash turns them into mountains, ocean floor and a climate. You paint the surface over that, and get:

- an **Inkscape** template per body, where you paint;
- a **QGIS** project per body, on that body's own coordinate reference system, with the plates, terrain and climate as layers;
- a **Blender** scene of the planet and its moons, lit by its star and animated over one orbit of the outermost moon.

```
my-world.yml ─> map init ─> QGIS: draw plates ─> map tectonics ─> map terrain ─> map climate
                                                                      │               │
                     Inkscape: paint over the DEM <── height channel ─┘     QGIS: Köppen, rain, winds
                              │
                         export.sh ─> map georeference ─> QGIS project, Blender scene
```

shamash never runs Inkscape, QGIS or Blender itself. It writes data plus a small script for each application, and you run the script. That keeps shamash free of three heavy dependencies, and you can read every script before it touches anything. `build.sh` in every project runs the whole chain in one go; the steps below show what it does, one at a time.

## What you need

| | Verified with | Notes |
|---|---|---|
| shamash-core | branch `feature/tectonics` | brings naturedynamics and shamash-orogen (plates, terrain, climate) |
| QGIS | 4.2.2 | with its Python bindings, to draw plates and look at the results |
| Inkscape | 1.4.4 | on `PATH` as `inkscape`, to paint and export |
| Blender | 5.2 | **5.0 or newer**, for the 3D scene |
| GDAL | 3.13 | optional, for checking georeferencing with `gdalinfo` |

## 0. See it working first

With the seed world, `map init` starts from real data: NASA's Blue Marble for March, NOAA's ETOPO elevations, NASA's night lights and clouds, Natural Earth's lakes and NASA's Moon kit. One script then builds everything:

```bash
shamash map init earth earth-sample
./earth-sample/build.sh
blender earth-sample/blender/scene.blend
```

`earth-sample/ATTRIBUTION.md` credits each source. Nothing is drawn in its tectonics, so `build.sh` skips plates, terrain and climate with a warning each; everything else works. For your own world, start at step 1.

## 1. A world

```bash
shamash new my-world.yml          # a copy of the seed world: Sol, Earth and the Moon
shamash -w my-world.yml -p        # everything it computes from that
```

Edit `my-world.yml` into your world: the star's mass and age, the planet's mass, density, distance, day length, atmosphere. `shamash -w my-world.yml` alone loads it and says nothing if it is valid, and names the field if it is not. `shamash create` adds bodies without editing YAML by hand:

```bash
shamash create Moon earth -w my-world.yml     # asks for what it needs
```

Three fields matter most for what follows:

- **`axial_tilt`** of the planet: places the tropics and polar circles on the map, tilts the globe in Blender, and gives the climate its seasons. Without one, shamash warns and draws no circles, an upright globe and a climate without seasons.
- **`greenhouse_effect`**: the atmosphere's effective emissivity, so *lower is warmer* (Earth 0.615). It sets the planet's temperature, and the climate model keeps its global mean.
- **`albedo_bond`**: how much starlight the planet reflects (Earth 0.306).

## 2. Start a map project

```bash
shamash map init earth earth-map -w my-world.yml
cd earth-map
```

`earth` is the planet's id in the world file. This creates:

```
earth-map/
  map.yml             which world, which bodies, their sizes, elevation ranges and settings
  export.sh           exports everything QGIS and Blender read, through Inkscape
  build.sh            runs every step below in order
  earth/map.svg       10000 x 5000 px; earth_moon_1/map.svg, 4096 x 2048 px, for each moon
```

`--width` and `--moon-width` set the long edge in pixels, `--major` and `--minor` the grid spacing in degrees (30° and 10°). `map.yml` names the world file relative to the project, so the project can move, and every later `shamash map ...` reloads that world on its own; `-w` is refused there. From now on every map command runs in the project directory, so it needs no directory argument.

Every template is **equirectangular**: longitude −180° to +180° left to right, latitude +90° to −90° top to bottom, the same number of degrees per pixel both ways. Sphere UV mapping and GIS reprojection both expect that. The poles look stretched; QGIS shows them undistorted (step 9).

Run the whole chain once, so QGIS has a project to draw in:

```bash
./build.sh
```

It warns that nothing is drawn yet and that `map.png` is blank, and builds `qgis/earth.qgz` anyway. GDAL also prints `ERROR 1: map.png, band 1: Failed to compute statistics, no valid pixels found`, three lines per body: that is QGIS looking at the empty map, and harmless.

## 3. Draw the tectonic plates

**Or generate them.** `shamash map plates` makes phase 1 from the planet's `Tectonics`: plates broken out of a mantle convection flow, one arrow per plate over the timeline, and continents gathered over the sinking mantle. The seed world has Earth's; `shamash create Tectonics earth -w my-world.yml` adds one to yours, with Earth's mantle as the default. Then rebuild, and QGIS opens with the three layers below already filled, to edit like a drawing:

```bash
shamash map plates
./build.sh
```

`tectonics: {seed: 0, resolution: 1.0}` in `map.yml` picks the layout and the grid it is computed on, in degrees. `--overwrite` replaces an earlier generation or a drawing (kept as `plates.gpkg.bak`). A planet whose lithosphere is too strong to break, like Venus, gets one plate that stands still, and a warning. A small plate that spins about a pole inside itself gets an arrow from its centre: that moves the plate but loses the spin, and `map plates` says how many there are.

To draw them by hand instead:

Open `qgis/earth.qgz`. The group **tectonics phase-1 / drawn** has three layers in `earth/tectonics/phase-1/plates.gpkg`, on the planet's own latitude and longitude:

| Layer | Draw | Fields |
|---|---|---|
| **plates** | polygons that together cover the globe, without gaps or overlaps | `name`, and `plate_id` if you want to choose it (otherwise 101, 102, ... in drawing order) |
| **motion** | one line per moving plate, from where a point of it is at the start of the timeline to where it ends up | `plate_id`, or leave it empty and start the line inside the plate |
| **continents** | polygons of continental crust, anywhere: they ride on the plates they lie on | `name` |

The timeline is `tectonics: {duration: 200, step: 10}` in `map.yml`, in millions of years: the drawing is the planet 200 Myr ago, and each arrow is where its plate goes until the present. A plate without an arrow stands still.

Use snapping (*Project → Snapping Options*, snap to vertices and segments) so neighbouring plates share their edges. Small slivers where they don't meet exactly are fixed for you; larger gaps and overlaps are listed when you reconstruct.

**Across the seam and over the poles.** QGIS cannot pan past ±180°. To draw a plate across it, switch the canvas CRS (bottom right) to *Earth - Sphere / Ocentric / Equirectangular, clon = 180*, where the seam is in the middle of the map; for a polar plate, to *North Polar* or *South Polar*. All are in the user-defined list. shamash reads every edge the short way round, so **no single edge may be wider than 180° of longitude**; add a vertex in the middle of a long one.

Save the edits (the pencil icon).

## 4. Reconstruct

```bash
shamash map tectonics
```

Each arrow becomes a rotation about an Euler pole. The plates are turned step by step, and the continents are carried along. The report says how well the drawing tiles the globe:

```
slivers along shared edges resolved: 1.02% of the surface where plates overlapped, 0.21% where none reached
as drawn (200 Ma) the plates overlap on 0.00% of the surface and leave 0.00% uncovered
at 0 Ma the plates overlap on 24.26% of the surface and leave 24.26% uncovered
```

As drawn, both should be 0%. If not, the lines below the report name each overlap or gap, its plates and their feature ids, and where it is. A large overlap is usually an edge wider than 180°. At 0 Ma, plates that converged overlap and plates that diverged leave gaps, by the same area. That is the tectonics.

To see the result, rebuild the QGIS project:

```bash
shamash map qgis && QT_QPA_PLATFORM=offscreen python3 qgis/build_project.py --overwrite
```

The group **tectonics phase-1 / reconstructed** has the plates and continents every 10 Myr; 0 Ma is shown. To look at it in GPlates instead, open the files `map tectonics` names at the end of its output.

**Chapters.** A world's history can come in phases: a supercontinent, then its breakup.

```bash
shamash map next-phase
```

This starts `phase-2` from the end of `phase-1`, with overlaps resolved, gaps closed along mid-ocean ridges and collided continents merged. Rebuild the QGIS project, and phase 2's plates and continents are drawn already. Add its arrows and run `map tectonics` again. **Draw arrows in every phase you build terrain from**: `map terrain` reads only the latest phase, and a phase whose plates stand still has no collisions, so its world comes out nearly flat. Only the latest phase is editable. Change `tectonics.duration` in `map.yml` before reconstructing a phase to give it its own length.

## 5. Terrain

```bash
shamash map terrain
```

shamash-orogen turns the latest phase into a global elevation map, `earth/terrain/dem.png`, 0.1° per pixel by default (`terrain: {resolution, seed}` in `map.yml`). It takes about two minutes. It contains:

- ocean floor from the age of the crust: shallow at the ridges, deep where it is old;
- mountain ranges and plateaus where continents collided;
- trenches and volcanic arcs where ocean crust dives under a plate;
- rifts where plates pulled apart;
- fractal detail, rougher in the mountains, and relief scaled to the planet's gravity.

QGIS shows it in a **terrain** group, coloured and hillshaded. In Inkscape it is at the bottom of the **height** layer, under anything you paint there.

## 6. Climate

```bash
shamash map climate
```

shamash-orogen's climate model runs on `dem.png` and the world, in seconds on a 1° grid (`climate: {resolution}` in `map.yml`):

1. It takes the star's light over the planet's year, season by season.
2. It warms land and sea at their own pace and spreads heat towards the poles, moister air carrying more.
3. The winds drive ocean gyres: warm currents run poleward along the western side of each ocean (a Gulf Stream, a Kuroshio), cold water wells up along coasts where the wind pushes the sea offshore, which makes the coastal deserts.
4. Ice and snow brighten the albedo.
5. It works out Hadley cells from how fast the planet turns, and the rain belts and winds they bring.
6. It classifies every land cell by Köppen–Geiger.

It writes into `earth/climate/`, and QGIS shows them in a **climate** group: the Köppen classes, mean temperature, precipitation, the surface winds at both solstices and the ocean currents. The global mean is the planet's own surface temperature at sea level, so a world that is temperate in the world file stays temperate here.

It is a worldbuilding model, quick enough to rerun after every change, not a weather simulation. On Earth it gets 65% of land in the right main class (tropical, dry, temperate, cold, polar). It is weakest on monsoons and on Arctic summers, which come out too cold; Europe's mild west is milder than without the currents, but still cooler than the real one. A planet without `axial_tilt` gets no seasons.

## 7. Paint in Inkscape

Open `earth/map.svg`. The Layers panel (Ctrl+Shift+L) shows, bottom to top:

| Layer | Who owns it | What it is for |
|---|---|---|
| **surface** | you | the colours of the ground: land, sea, ice, deserts. Add as many layers of your own as you like |
| **height** | you, hidden | elevation as grey, with the terrain's `dem_8bit.png` at the bottom |
| **water** | you, hidden | lakes above sea level, in any colour; only *where* matters |
| **night** | you, hidden | city lights, in the colour they should glow |
| **clouds** | you, hidden | clouds, usually white; transparency counts |
| **shamash: tectonics** | shamash, locked | the latest phase's plates and continents at the present, to paint coastlines along |
| **shamash: grid** | shamash, locked | graticule, tropics and polar circles |
| **shamash: orbits** | shamash, locked | where each moon stands overhead over the Blender loop |

The channel layers start hidden so they don't cover your surface; show the one you're working on. They export separately either way. **shamash's layers are locked** and `shamash map refresh` replaces them; hide them if they're in the way, and hiding survives.

**Height** is grey from black to white over the body's elevation range in `map.yml`, by default −11200 m to +9200 m, 80 m per grey step:

| grey | elevation |
|---|---|
| `#000000` | −11200 m |
| `#8C8C8C` | **0 m, sea level**, and what unpainted ground exports as |
| `#FFFFFF` | +9200 m |

Paint over the DEM to change it: lighter is higher. **Height is also where the oceans are**: on a body with `ocean: true` in `map.yml` (by default every body with an atmosphere), everything at or below sea level is sea. Inkscape renders at 8 bits, so heights come in 80 m steps whatever you paint with. To change the range, edit `elevation:` in `map.yml` and run `shamash map refresh`.

Close the SVG in Inkscape, or save it, before `shamash map refresh` or `map terrain`: Inkscape doesn't notice a file changing under it, and saving afterwards would overwrite shamash's change. `map.svg.bak` holds the version from before.

## 8. Export and georeference

```bash
./export.sh
shamash map georeference
```

`export.sh` runs Inkscape once per file and writes beside each SVG `map.png` (everything you painted, without shamash's layers and the channels), `height.png` (16-bit grey, unpainted ground at sea level) and `water.png`, `night.png`, `clouds.png`. It hides and shows layers in Inkscape's memory only; your SVG is not changed. Don't use Inkscape's Export dialog: it includes the grid and exports unpainted height as white, the *highest* elevation.

`georeference` writes two small files beside each PNG that GDAL and QGIS read: `map.pgw`, where the image lies on the body's sphere, and `map.png.aux.xml`, its coordinate reference system, and for `height.png` the scale from grey to metres. Rerun it when a PNG's size changes or a channel is exported for the first time. To check:

```bash
gdalinfo earth/map.png        # corners at 180°W/90°N and 180°E/90°S
```

## 9. QGIS

```bash
shamash map qgis
QT_QPA_PLATFORM=offscreen python3 qgis/build_project.py --overwrite
```

The second line needs QGIS's Python: on Arch the system `python3`, elsewhere the one bundled with QGIS (set `QGIS_PYTHON` for `build.sh`). From QGIS's Python console: `p = "/abs/path/qgis/build_project.py"; exec(open(p).read(), {"__file__": p})`.

It writes `qgis/earth.qgz` and one per moon: a planet and its moon are different spheres. Each has the body's `map.png` as a basemap on its own CRS, and the tectonics, terrain and climate groups. Your drawn plates live in `plates.gpkg`, not in the `.qgz`, so rebuilding never loses them. Every projection shamash knows is saved as a user-defined CRS in your QGIS profile: geographic, equirectangular (seam at 180° or at 0°), north and south polar, sinusoidal, Mollweide and transverse Mercator.

## 10. Blender

```bash
shamash map blender
blender -b --python-exit-code 1 -P blender/build_scene.py -- --overwrite
blender blender/scene.blend
```

**Keep `--python-exit-code 1`**: without it Blender reports success even when the script fails.

- **The moment**: the planet's vernal equinox, at true scale, one Blender unit per planet radius.
- **Light**: the star's real colour, angular size and brightness, with exposure adapted the way an eye would, so a world around a dim red star looks as bright as Earth, only redder.
- **Surface**: `map.png` over a grey of the albedo, with height as relief, glossy oceans below sea level, city lights on the night side, clouds 10 km up, and an atmosphere glowing at the limb in its computed sky colour.
- **Motion**: 240 frames at 24 fps over one orbit of the outermost moon, with the moon on its real orbit and the planet at its real day length.
- **Cameras**: *close*, *wide*, and one *locked* to each body. Place them under `camera: {lat, lon, distance}` in `map.yml`.

Every body also has a scene *observer on Earth*: someone standing there (`observer: {lat, lon, azimuth}` in `map.yml`) watching one of its days, with a physical sky. Render a moment with `blender -b blender/scene.blend -S "observer on Earth" -f 5431`; `-S` picks the scene.

Rebuilding `scene.blend` starts from scratch; keep your own Blender work in a separate `.blend` that links from it.

## 11. The loop: change something, see it everywhere

| You changed | Run |
|---|---|
| a painted layer | `./export.sh`: QGIS and Blender read the PNGs, so reopening shows it (Blender: *Image → Reload*) |
| a channel, exported for the first time | `shamash map georeference`, then `shamash map blender` and the Blender script |
| plates or arrows | `shamash map tectonics`, `map refresh` (the guide layer), `map terrain`, `map climate` |
| the world (tilt, star, day length, a moon) | `./build.sh` |
| shamash itself, after an update | `shamash map refresh`, then `./build.sh` |

`./build.sh` runs, in order: `map tectonics`, `map refresh`, `map terrain`, `map climate`, `export.sh`, `map georeference`, `map qgis` with its script, `map blender` with its script. It rebuilds the `.qgz` files and `scene.blend` from scratch, and uses the same shamash that created the project.

## When something looks wrong

| Symptom | Cause |
|---|---|
| `map tectonics` lists a large overlap as drawn | an edge wider than 180° of longitude, read the short way round; add a vertex in its middle |
| `map tectonics` lists gaps "no plate" | the plates don't cover the globe there; snap the neighbours together |
| `map terrain` or `map climate` does nothing but warn | nothing reconstructed yet (`map tectonics`), or no `dem.png` yet (`map terrain`) |
| The climate has no seasons | the planet has no `axial_tilt` in the world file |
| Height is at the maximum where you painted nothing | the PNG came from Inkscape's Export dialog, not `export.sh` |
| The grid shows on the Blender globe | same: export with `export.sh` |
| A moon is plain grey in Blender | its `map.png` doesn't exist yet; export, then rebuild |
| QGIS puts the map in the wrong place | `shamash map georeference` hasn't run since the export |
| `build_project.py` says "not georeferenced" | same |
| The Blender build "succeeded" but nothing changed | it refused to overwrite and `--python-exit-code 1` was missing |
| `georeference` says a `map.png` is blank | nothing painted outside shamash's layers and the channels |
| `georeference` says a PNG is "not 2:1" | the drawing was exported instead of the page |
| Blender prints `No module named 'cattrs'` and `already registered` tracebacks, and the scene builds anyway | Blender's own extensions add-on is missing a dependency of the distribution's package (seen on Arch); not shamash's |
| QGIS treats a near-Earth-sized world as Earth | PROJ guesses the body from the radius; 6,330–6,423 km looks like Earth to it |

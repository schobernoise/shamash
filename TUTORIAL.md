# From a world file to a map, a GIS and a globe

This walks through the connected setup shamash-core 2026.4.0 builds around one planet:

- an **Inkscape** template per body, where you paint the surface;
- a **QGIS** project per body, on that body's own coordinate reference system;
- a **Blender** scene of the planet and its moons, lit by its star and animated over one orbit of the outermost moon.

All three read the same PNGs, which you export from Inkscape. Paint a coastline once and it shows up in all three places.

```
world.yml ──> shamash map init ──> earth-map/earth/map.svg ──(you paint)──> export.sh
                                                                               │
                                       earth-map/earth/*.png  <────────────────┘
                                         │              │
                         shamash map georef      shamash map blender
                                         │              │
                         shamash map qgis          blender -b ... build_scene.py
                                         │              │
                                   qgis/earth.qgz   blender/scene.blend
```

shamash never runs Inkscape, QGIS or Blender itself. It writes data plus a small script for each application, and you run the script. That keeps shamash free of three heavy dependencies, and you can read every script before it touches anything.

## What you need

| | Verified with | Notes |
|---|---|---|
| shamash-core | 2026.4.0 | `pip install shamash-core` (brings naturedynamics 1.2) |
| Inkscape | 1.4.4 | must be on `PATH` as `inkscape` |
| QGIS | 4.2.1 | with its Python bindings; the script is written to also run on QGIS 3, but that is untested |
| Blender | 5.2 | **5.0 or newer**: the script uses Blender 5's engine and animation APIs |
| GDAL | 3.13 | optional, for checking georeferencing with `gdalinfo` |

## 0. See it working first

Without `-w`, `map init` uses the seed world, Earth and the Moon, and starts both templates from real data: NASA's Blue Marble for March, NOAA's ETOPO elevations, NASA's night lights and clouds, Natural Earth's lakes, and NASA's Moon kit. One script then builds everything:

```bash
shamash map init earth earth-sample
./earth-sample/setup.sh
blender earth-sample/blender/scene.blend
```

`earth-sample/ATTRIBUTION.md` credits each source. The rasters are linked into the SVGs from `earth/assets/`, so you can paint over them, and Natural Earth's coastlines sit in a hidden **land** layer to redraw from. Everything below works the same on this project; for your own world, start at step 1.

## 1. A world to map

A map project is built from a world file. Start from a copy of the seed world, which is Sol, Earth and the Moon:

```bash
shamash -i my-world.yml
```

The one field mapping cares about is the planet's `axial_tilt`: it places the tropics and polar circles on the grid and tilts the globe in Blender. The seed world sets it to 23.44°. A world without one still works: the grid is drawn without those circles, the globe stands upright, and shamash prints a warning saying how to add them.

## 2. Start a map project

```bash
shamash map init earth earth-map -w my-world.yml
```

`earth` is the planet's id in the world file. This creates:

```
earth-map/
  map.yml             # which world, which bodies, their sizes and elevation ranges
  export.sh           # exports everything Blender and QGIS read
  setup.sh            # regenerates everything: grid, PNGs, georeferencing, QGIS, Blender
  earth/map.svg       # 10000 x 5000 px
  earth_moon_1/map.svg   # 4096 x 2048 px; every moon gets one
```

Options:
- `--width` / `--moon-width` set the long edge in pixels.
- `--major` / `--minor` set the grid spacing in degrees (default 30° and 10°).

Every template is **equirectangular**. Longitude runs from −180° on the left to +180° on the right, latitude from +90° at the top to −90° at the bottom, and each pixel is the same number of degrees in both directions. This is the format a sphere's UV mapping and GIS reprojection both expect. Other views, such as the poles, come later from QGIS.

`map.yml` records the world file's absolute path. Every later `shamash map ...` command reloads that world on its own, so you don't pass `-w` again; it is refused if you do.

## 3. Paint in Inkscape

Open `earth-map/earth/map.svg`. The Layers panel (Ctrl+Shift+L) shows, bottom to top:

| Layer | Who owns it | What it is for |
|---|---|---|
| **surface** | you | the colours of the ground: land, sea, ice, deserts. Add as many layers of your own as you like; all of them count as surface. |
| **height** | you, hidden | elevation as grey (see below) |
| **water** | you, hidden | lakes above sea level, in any colour; only *where* matters. Oceans come from height (see below) |
| **night** | you, hidden | city lights, in the colour you want them to glow |
| **clouds** | you, hidden | clouds, usually white; transparency counts |
| **shamash: grid** | shamash, locked | minor and major graticule, tropics and polar circles |
| **shamash: orbits** | shamash, locked | on a planet: where each moon stands overhead over the Blender loop (its ground track) |

The four channel layers start hidden so they don't cover your surface while you paint. Show the one you're working on. They export separately either way, so their visibility in Inkscape doesn't matter.

**The grid is shamash's.** It is locked, and `shamash map grid` replaces it wholesale. Don't draw on it; hide it if it's in the way. Hiding survives a redraw.

**Height** is grey from black to white over the body's elevation range in `map.yml`. The default runs from −11200 m (black) to +9200 m (white), so each 8-bit grey step is 80 m:

| grey | elevation |
|---|---|
| `#000000` | −11200 m (deepest trench) |
| `#8C8C8C` | **0 m (sea level)**, and what unpainted ground exports as |
| `#FFFFFF` | +9200 m |

Paint the sea floor darker than `#8C8C8C` and land lighter. **Height is also where the oceans are**: on a body with `ocean: true` in `map.yml` (by default every body with an atmosphere, so not an airless moon), everything at or below sea level is sea, and that includes everything you haven't painted. A fresh planet is an ocean world until you raise land in this layer. Inkscape renders everything at 8 bits per channel, gradients and blurs included, so heights come in 80 m steps whatever you paint with. A blur still softens a mountain range, in 80 m terraces. To change the range, edit `elevation:` for that body in `map.yml`. shamash nudges a range that straddles 0 m so sea level stays exactly on one grey step, and warns when it does. Then run `shamash map layers earth-map` to rewrite `export.sh`.

Equirectangular maps stretch towards the poles. A circle painted at 60°N covers half as much ground as it looks. That is the projection, not a bug; check polar regions in QGIS's polar view (step 6).

## 4. Export

```bash
./earth-map/export.sh
```

The script runs Inkscape once per file and writes next to each SVG:

| File | Contents |
|---|---|
| `map.png` | everything you painted, **without** the grid and the channels |
| `height.png` | 16-bit greyscale, unpainted ground at sea level |
| `water.png`, `night.png`, `clouds.png` | each channel alone, read by its transparency |

It hides and shows layers only in Inkscape's memory; your SVG on disk is not changed. A channel you never painted exports as a fully transparent PNG, which does no harm.

Don't export through Inkscape's own Export dialog. It includes the grid, and Inkscape fills unpainted height pixels with white, which reads as the *highest* elevation. `export.sh` handles both.

Projects started before channel layers existed can catch up with `shamash map layers earth-map`. It adds the missing layers, leaves everything you painted alone, and rewrites `export.sh`.

## 5. Georeference

```bash
shamash map georef earth-map
```

PNGs carry no coordinates, so this writes two small files beside each exported PNG that GDAL, and with it QGIS, reads:

- `map.pgw`, a world file: where the image lies, in metres on the body's sphere.
- `map.png.aux.xml`: the body's coordinate reference system (the same WKT `shamash crs earth --projection equirectangular` prints). For `height.png` it also holds the scale that turns its grey into metres.

It reads each PNG's size from the file itself, so an export at any resolution is placed correctly. A body you haven't exported yet gets a warning, not an error, and so does a `map.png` with nothing on it. To check:

```bash
gdalinfo earth-map/earth/map.png          # corners at 180°W/90°N and 180°E/90°S
gdal_translate -unscale -ot Float32 earth-map/earth/height.png /tmp/h.tif
gdallocationinfo -valonly /tmp/h.tif 100 100    # metres
```

Rerun `georef` when a PNG's size changes, when the world's radius changes, or the first time a channel is exported.

## 6. QGIS

```bash
shamash map qgis earth-map
QT_QPA_PLATFORM=offscreen python3 earth-map/qgis/build_project.py
```

The second line needs a Python that has QGIS's bindings. On Arch that is the system `python3`; on other systems use the Python bundled with QGIS. You can also run the script from QGIS's Python console:

```python
p = "/abs/path/earth-map/qgis/build_project.py"
exec(open(p).read(), {"__file__": p})
```

It writes `earth-map/qgis/earth.qgz` and `earth_moon_1.qgz`: one project per body, because a planet and its moon are different spheres and don't belong on one canvas. Each has the body's `map.png` as a basemap, on the body's own CRS. Bodies not exported yet are skipped by name.

It also saves every projection shamash knows for the body as a **user-defined CRS** in your QGIS profile:
- geographic and equirectangular;
- north and south polar stereographic;
- sinusoidal, Mollweide and transverse Mercator.

To see the poles without distortion, click the CRS button in the bottom-right corner and pick *Earth - Sphere / Ocentric / North Polar* from the user-defined list. Re-running the script updates those entries instead of duplicating them. It refuses to overwrite an existing `.qgz` unless you pass `--overwrite`, so a project you have worked in stays safe.

The height map is georeferenced in metres, so you can add `height.png` yourself as a raster layer and use it as a DEM, for hillshade or contours. The build script doesn't add it yet.

## 7. Blender

```bash
shamash map blender earth-map
blender -b --python-exit-code 1 -P earth-map/blender/build_scene.py
blender earth-map/blender/scene.blend
```

**Keep `--python-exit-code 1`.** Without it Blender exits successfully even when the script fails, for example when it refuses to overwrite an existing `scene.blend`. That refusal is lifted with `-- --overwrite` at the end of the command.

What you get:

- **The moment:** the planet's vernal equinox, which is when the world file's `subsolar_longitude` is defined. The star stands over the equator at that longitude.
- **Scale:** true scale, with one Blender unit per planet radius. The Moon is about 60 units away and a quarter of Earth's size, so in the wide view it's honestly small.
- **Light:**
  - The sun lamp has the star's real colour, its real angular size and its real brightness at that distance, in W/m².
  - Exposure adapts to it, so a world around a dim red star looks as bright as Earth does to us, only redder.
  - Stars in the background are physically too faint to show at daylight exposure. Raise the exposure in *Render Properties → Color Management* by about 20 stops to reveal them.
- **Surface:** your `map.png` over a grey of the planet's albedo, so unpainted ground looks like bare rock, not black. On top of that:
  - height as relief shading;
  - oceans below sea level, and painted lakes, as smooth water that catches a glint of the star;
  - city lights glowing only on the night side;
  - clouds on a shell 10 km up;
  - a thin atmosphere glow at the limb, tinted with the world's computed sky colour.
- **Motion:** 240 frames at 24 fps cover one orbit of the outermost moon. The moon follows its real elliptical orbit, the planet spins at its real day length, and the star drifts as the planet moves along its own orbit. The loop point is seamless for the moon; the spin and the star jump there, because a month is not a whole number of days.
- **Cameras:** *close* (Google-Earth-like) and *wide*, which keeps the moon in frame for the whole loop, plus one *locked* camera per body that turns with it, like a geostationary satellite. Place each in `map.yml` under that body's `camera: {lat, lon, distance}` (distance in body radii from its centre; default 0°, 0°, 3). Switch with *Scene Properties → Camera*. Eevee renders all of them.

**Standing on a body.** Every body also gets a scene of its own, *observer on Earth*, *observer on earth_moon_1*: someone standing on it, eye height from the world file's `height_observer`, watching one of its days (for a tidally locked moon, a month) in 7200 frames. Choose where they stand and which way they look in `map.yml` under that body's `observer: {lat, lon, azimuth}` (azimuth clockwise from north; the default 0°, 0°, 90° faces sunrise on the equator). The sky is physical: a blue day, red twilight, the setting sun dimmed and reddened, a pale daytime moon, and on an airless moon a black sky with the planet hanging still. Render a moment with:

```bash
blender -b earth-map/blender/scene.blend -S "observer on Earth" -f 5431
```

`-S` matters: it picks the scene. Frame numbers are 12 seconds of Earth's day each; the frame of a sunrise is wherever the star crosses the horizon, which depends on where you stand.

The relief at true scale is subtle from orbit. Everest is 0.14% of Earth's radius, so expect shading, not visible mountains.

## 8. The loop: change something, see it everywhere

**You repainted:**

```bash
./earth-map/export.sh
```

That's all. QGIS and Blender reference the PNGs rather than copying them, so reopening the project shows the new map. In a running Blender, reload the images with *Image → Reload*.

**You exported a channel for the first time:**

```bash
shamash map georef earth-map
shamash map blender earth-map
blender -b --python-exit-code 1 -P earth-map/blender/build_scene.py -- --overwrite
```

The Blender scene wires in only the channels that existed when it was built.

**You changed the world** (tilt, day length, star, moon orbit), or you want everything rebuilt:

```bash
./earth-map/setup.sh
```

It runs every step below in order, through the same shamash that created the project, and rebuilds the QGIS projects and `scene.blend` from scratch. Set `QGIS_PYTHON` or `BLENDER` if those aren't `python3` and `blender` on your `PATH`. Step by step, it is:

```bash
shamash map grid earth-map        # redraws the grid in every SVG; copies each to map.svg.bak first
./earth-map/export.sh
shamash map georef earth-map
shamash map blender earth-map
blender -b --python-exit-code 1 -P earth-map/blender/build_scene.py -- --overwrite
```

Rebuilding `scene.blend` starts it from scratch. Keep your own Blender work (custom cameras, compositing, renders) in a separate `.blend` that links or appends from the generated one, and it survives every rebuild.

**Close the SVG in Inkscape, or at least save it, before `shamash map grid` or `map layers`.** Inkscape doesn't notice a file changing underneath it, and saving afterwards would overwrite shamash's redraw. If that happens, `map.svg.bak` holds the version from before the redraw.

## When something looks wrong

| Symptom | Cause |
|---|---|
| Height in QGIS or Blender is at the maximum where you painted nothing | the PNG came from Inkscape's Export dialog, not `export.sh` |
| The grid shows on the Blender globe | same: export with `export.sh` |
| A moon is plain grey in Blender | its `map.png` doesn't exist yet; export, then rebuild |
| QGIS puts the map in the wrong place or on the wrong CRS | `shamash map georef` hasn't run since the export (`gdalinfo` shows it) |
| Blender build "succeeded" but nothing changed | the script refused to overwrite and `--python-exit-code 1` was missing |
| `map georef` says a `map.png` is blank | nothing is painted in that body's `map.svg` outside the grid and channels, or you painted a different copy of it |
| `map georef` says a PNG is "not 2:1" | the drawing was exported instead of the page |
| QGIS treats a near-Earth-sized world as Earth | PROJ guesses the body from the radius; spheres between roughly 6,330 and 6,423 km look like Earth to it |

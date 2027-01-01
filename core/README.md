# shamash-core

## Getting started

```bash
pip install shamash-core
shamash -p
```

The distribution is `shamash-core`; the command and the import name are both `shamash`.

For development, a Makefile is provided:

```bash
make venv
uv pip install --python venv/bin/python -e ../../naturedynamics   # the physics backend, as a sibling checkout
make install
make run
make test
```

Without `-w`, shamash reads the seed world packaged at `src/shamash/data/default.yml`, that is the solar system containing Earth and the Sun. `make run` runs `shamash -p`, which prints it with everything computed.

### The `shamash` command

```
shamash [-w WORLD] [-p | -e PATH] [-f yaml|json|csv] [-l]
shamash new PATH [-y]
shamash create TYPE [PARENT] [--set KEY=VALUE]... [--answer NAME=VALUE]... [--id ID] [-y] -w WORLD
shamash crs BODY [--projection NAME] [--central-meridian DEG] [-w WORLD]
shamash map init BODY DIR [-w WORLD] [--width PX] [--moon-width PX] [--major DEG] [--minor DEG]
shamash map ACTION [DIR]
```

shamash computes a world from a world file (stars, planets, moons, orbits, atmospheres) and builds things from it: a map project per planet, with Photoshop/Inkscape templates to paint, a QGIS project, a Blender scene, and from drawn plate tectonics a terrain and a climate. Without `-w` it uses the seed world: Sol, Earth and the Moon. A bare `shamash` prints this usage.

**Options** (work before or after a command)

|                                |                                                                                                           |
| ------------------------------ | --------------------------------------------------------------------------------------------------------- |
| `-w, --worldfile PATH`         | the world file to read; with `create`, also the one it changes. Alone, it just loads and checks the world |
| `-p, --print`                  | print the computed world to stdout                                                                        |
| `-e, --export PATH`            | write it to PATH instead. `-p` and `-e` write the same text, which loads back with `-w`                   |
| `-f, --format yaml\|json\|csv` | notation for `-p`/`-e`. csv is one row per value, for spreadsheets, and does not load back                |
| `-l, --log`                    | also write the log (always on stderr) to `settings.log_file`                                              |

**Commands**

|                        |                                                                                                                                                                                                                                                                                                                                                                 |
| ---------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `new PATH`             | copy the seed world to PATH, to edit into your own. Asks before overwriting unless `-y`                                                                                                                                                                                                                                                                         |
| `create TYPE [PARENT]` | add a Star, Planet, Moon, Orbit, Atmosphere, Biosphere or Magnetosphere to the world in `-w` (or write the result to `-e`). Asks for required fields; `--set mass=1.0:MSol` gives one (values are SI unless a unit follows the colon), `--answer strategy=add` settles a choice. With no terminal and something left to ask, it fails and names what is missing |
| `crs BODY`             | print the body's coordinate reference system (WKT2, a sphere of its radius) for QGIS, GDAL or PROJ. Projections: geographic, equirectangular, north-polar, south-polar, sinusoidal, mollweide, transverse-mercator. PROJ takes any sphere of 6,330–6,423 km for Earth                                                                                           |
| `map init BODY DIR`    | start a map project in DIR for BODY and its moons: one equirectangular Inkscape template per body (a sample Earth and Moon from public data with the seed world, downloaded once into the cache; `SHAMASH_SAMPLES` points at a local copy instead), `map.yml`, `export.sh` and `build.sh`                                                                       |
| `map ACTION [DIR]`     | one step on an existing map project, DIR or the current directory; see below. The project's `map.yml` names its world, so `-w` is refused                                                                                                                                                                                                                       |

**Map actions**, in the order a project uses them:

| Action          | Reads                                                 | Writes                                                                                                                                                                                                           |
| --------------- | ----------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `refresh`       | the world, map.yml                                    | shamash's locked layers in every `map.svg` (grid, tropics, moon tracks, tectonics guide), missing channel layers, `export.sh`, `build.sh`; `map.svg.bak` first. Run after changing the world or updating shamash |
| `georeference`  | the PNGs `export.sh` wrote                            | `.pgw` + `.aux.xml` beside each, so GDAL and QGIS place them on the body's sphere; the height map in metres                                                                                                      |
| `qgis`          |                                                       | `<body>/qgis/project.json` + `build_project.py` per body; run each with QGIS's Python for that body's `.qgz`                                                                                                     |
| `blender`       |                                                       | `blender/scene.json` + `build_scene.py`; run that with `blender -b --python-exit-code 1 -P` for `scene.blend`                                                                                                    |
| `plates`        | each body's `Tectonics`                               | `temp/seed/`: plates, arrows and continents generated from mantle convection, which QGIS turns into the drawing; `--overwrite` replaces one                                                                   |
| `tectonics`     | `<body>/tectonics/temp/plates.gpkg`, drawn in QGIS    | the snapshot `<body>-<years>` (the star's age at its end, which world.yml takes) reconstructed every `tectonics.step` Myr                                                                                                                                                        |
| `next-snapshot` | the latest snapshot's end                             | `temp/seed/`, which QGIS turns into the next drawing                                                                                                                                                             |
| `terrain`       | the latest snapshot                                   | `<body>/terrain/<body>-<years>/dem.png`, linked under the height channel                                                                                                                                                   |
| `climate`       | `dem.png`, the world                                  | `<body>/climate/v<n>/`: temperatures, precipitation, Köppen-Geiger classes, winds, ocean currents                                                                                                                |
| `variants`      | each body's step folders                              | lists every step's variants, the chosen one, what it was made from, and any chosen variant made from an upstream one no longer chosen                                                                            |
| `choose STEP N` |                                                       | the body's `map.yml` (`variants:`), and its channels relinked to the chosen variants                                                                                                                             |

`shamash map build` runs them all in order, with the Inkscape export and the QGIS and Blender scripts. The [command-line guide](../docs/guides/cli-guide.md) builds a planet step by step.

**Files** in a map project

```
export.sh, build.sh   written by shamash; export.sh needs Inkscape
<body>/map.yml       the body's settings
<body>/inkscape/map.svg  the template you paint; map.png and one PNG per channel in <body>/ after export
<body>/tectonics/     <body>-<years> per snapshot, temp while drawn: plates.gpkg, reconstructed/, next/
<body>/terrain/v<n>/   dem.png: one folder per variant, the chosen one named in <body>/map.yml
<body>/climate/v<n>/   *.asc grids, koppen.json, winds_*.geojson, currents.geojson, planet.json
                      (erosion, hydrology, deserts and networks likewise)
<body>/qgis/         the data and script for the body's QGIS project, and the <body>.qgz it builds
blender/             the data and script for the Blender scene of all bodies
```

**Environment**: `QGIS_PYTHON` and `BLENDER` tell `build.sh` where QGIS's Python and Blender are (default `python3`, `blender`).

**Exit status**: 0 on success, 1 on any error, with the reason on stderr.

**Examples**

```bash
shamash -p                                    # the seed world, computed
shamash -f csv -p | awk -F, '$3 == "habitability"'
shamash new my-world.yml
shamash create Planet sol -w my-world.yml --answer strategy=add
shamash crs earth --projection north-polar > earth-north.wkt
shamash map init earth earth-map -w my-world.yml
cd earth-map && ./build.sh
```

### As a library

Everything the CLI does is reachable from Python. A world loads into a registry, every value on it is computed on access, and `Worldloader` turns it back into text:

```python
import shamash as sh

with sh.god.scope():
    loader = sh.services.Worldloader()
    loader.load(sh.services.BaseService.default_world_path())
    print(sh.god.summons("earth").habitability)
    print(loader.dumps(fmt="json"))
```

`god.scope()` gives the world a registry of its own, so two worlds can be computed at once without seeing each other — that is what shamash-server does per request.

`sh.utils.describe_entities()` is the per-type schema — every field and computed property with its unit, whether it is required, and its description — derived from the models rather than written down anywhere.

### Property documentation

Every field and computed property carries a `description`, and each has a long-form page with formulas and sources in the monorepo's [`docs/properties/<Type>/<name>.md`](../docs/properties). `make dist` copies them into the package (`scripts/copy_docs.sh`), and they ship inside it, so a server always hands out the pages for exactly the engine version it runs; shamash-server's web UI renders them. `make test` fails if a description has no page or a page documents nothing.

## Releases

Development happens on `origin` (`dev.fs.or.at`). A release is an annotated
tag on `main`, and `codeberg` only ever sees tagged states:

```bash
git push origin main                          # every day
git tag -a core-v2026.1.1 -m "CLI verbs and output formats"
git push origin --tags                        # keep the markers on dev too
git push codeberg main core-v2026.1.1         # publish
```

Each package of the monorepo tags its releases with its own prefix
(`core-v`, `orogen-v`, `server-v`, `desktop-v`); a plain `v` tag was a
release of the executables of shamash-gui, discontinued on 2026-11-20.
Core's tags were `v2026.x` before the monorepo.

Tags go to **both** remotes; commits go to `origin` until they are released.
Then the same commit goes to PyPI:

```bash
make publish-test   # TestPyPI, with $PYPI_TEST_TOKEN; check it installs
make publish        # PyPI, with $PYPI_TOKEN
```

That way the release history survives on the remote that has everything,
rather than only on the one it is published to.

So `git tag` is the list of releases, each heading below names one, and the
version in `pyproject.toml` is bumped in the commit the tag points at.
`__version__.py` reads it from there — see the note in `CLAUDE.md` about why
the checkout's `pyproject.toml` wins over `importlib.metadata`.

### 2026.17.0

- [x] Networks and Texture turn stale after new rivers, Networks after a
  newer `cities.gpkg`
- [x] Needs shamash-orogen 0.13.0: Terrain, Climate and Texture build faster,
  the climate settles on its mean, fewer roads, Erosion works without rain.
  Rebuilt worlds get a slightly different climate and other cities

### 2026.16.0

- [x] Stars from a table of real dwarfs, brightening with age; spectral
  class L; the habitable zone after Kopparapu et al. 2014. Saved worlds get
  the new values, built maps are not marked stale
- [x] Habitability: gas giants score 0, oxygen by partial pressure, the mean
  light of the orbit
- [x] `Moon.tidal_range_on_planet`, `Moon.tidal_force_on_planet` and
  `Planet.days_per_year`; backward spin and backward moons count as such
- [x] The Climate lens without an atmosphere
- [x] A gas typed `0_2` is refused with the reason
- [x] Needs naturedynamics 1.13 and shamash-orogen 0.12.0

### 2026.15.1

- [x] A whole `map build` needs no other program: the Inkscape export,
  georeferencing, QGIS and Blender run only when named (`--steps`,
  `--layers`)

### 2026.15.0

- [x] Timeline renders: a layer previewed at many moments between two
  markers (`map render`)
- [x] The Climate lens: a seasonal zonal energy balance per latitude band
- [x] A comet's argument of perihelion
- [x] Texture's `vegetation`: neutral or the Biosphere's plant colour
- [x] Presets work on Windows (their YAML is read as UTF-8)
- [x] Needs naturedynamics 1.12 and shamash-orogen 0.11.2

### 2026.14.0

- [x] Snapshots are moments: phases are spans of motion, a snapshot is a
  mark at any whole Myr (`map snapshot`), the present moves with
  `map extend`
- [x] A drawing as the end of a new snapshot (`map import --duration`);
  motion for still plates (`--give-motion`)
- [x] Previews at a moment between snapshots, kept in the project's
  preview cache; one preview resolution (`preview_resolution`)
- [x] Every property names its doc page; unique page names
- [x] Needs naturedynamics 1.10 and shamash-orogen 0.10.0

### 2026.13.0

- [x] Drawings read in longitude/latitude only and checked; Map Import of
  land, plates and continents from GeoPackage or GeoJSON, and of a texture
  image
- [x] Plates fitted to drawn continents; the reverse run, a drawing at the
  end of its snapshot; merged continents per frame
- [x] The greenhouse effect levels off (CO2 and methane optical depths from
  naturedynamics 1.9); oceans boil off above water's boiling or critical
  point
- [x] Planet presets (`map init --preset`) and the Earth template
  (`map init --template earth`); an imported DEM is kept
- [x] The property pages read from the monorepo's `docs/` vault
- [x] Licensed AGPL-3.0-or-later; 2026.12.0 and earlier stay MIT
- [x] Needs naturedynamics 1.10 and shamash-orogen 0.9.0

### 2026.12.0

- [x] Snapshots replace variants: a body's tectonics in snapshots named by
  the star's age (`<body>-<years>`), the Datum, a history of parameter
  changes, per-snapshot build states, map export
- [x] The greenhouse effect follows the atmosphere (a grey infrared optical
  depth), methane included
- [x] Rename an entity's id; offered units per field in the entity schema
- [x] Sources on every map layer; every markdown page in the monorepo's
  `docs/`, copied into the package
- [x] Tectonics carries the crust with the plates across snapshots; Terrain
  grows ranges from uplift, warps the coast, keeps lakes, writes
  `relief.png` and volcanoes, builds plateaus with dry, inward-draining
  interiors and sags over mantle downwellings; Erosion runs inside Terrain
  by default and keeps dry basins; Köppen classes per terrain cell; the
  texture redrawn
- [x] Progress from every step, verbose builds
- [x] Global time and the Epoch; asteroid belts and comets
- [x] Needs naturedynamics 1.8 and shamash-orogen 0.8.0; snapshots built
  before need Tectonics again

### 2026.11.0

- [x] Galaxies: `Galaxy` entities with a place in kpc, the Local Group from
      McConnachie 2012, a star's place in its galaxy (radius, azimuth, height)
      with its galactic year (baryonic Tully–Fisher), the stellar surface
      density there and its distance to the centre
- [x] Several solar systems per world; a star created on a galaxy joins it
- [x] A value outside a field's choices is refused on load, and an int
      field takes only whole numbers
- [x] Tectonics phases listed with their age offsets, the latest one
      removable
- [x] A solar-system scene per star leads the Blender file; the orbit and
      observer scenes follow when exactly one planet is mapped
- [x] Photoshop as a painting surface: `<id>/photoshop/map.psd`, written and
      exported by shamash, chosen per body with `painter` in `map.yml`
- [x] The texture step (`map texture`), a colour map under the painting
- [x] Previews for hydrology, deserts, networks and texture
- [x] Needs naturedynamics 1.6 and shamash-orogen 0.7.0

### 2026.10.0

- [x] One `map.yml` per body, in the body's folder, with the body's Inkscape
      template in `<id>/inkscape/` and its QGIS project in `<id>/qgis/`; a
      project's world is always its `world.yml`. Older projects convert the
      first time they are read
- [x] Numbered variants per map step: terrain, climate, erosion, hydrology,
      deserts and networks write into `<id>/<step>/v<n>/`, `--new-variant`
      branches, `map choose` and `map variants` pick and list them, and each
      variant records which upstream variants it was made from
- [x] The climate grids as map images (Köppen, mean temperature,
      precipitation)
- [x] Convection wells placed by hand in `map.yml` steer the generated
      plates; the reconstruction's frames can be listed and read
- [x] Lenses: insolation by latitude over the year, and a biosphere's light
      and leaf spectra (`sh.services.lenses`)
- [x] The entity schema carries what a form needs: spans, choices, presets,
      parent types, reference bodies, the main sequence and reference stars
- [x] Auroral ovals around the magnetic poles; the frost line, the asteroid
      and Kuiper belts and months per year from the spreadsheet; a star's age
      drives its luminosity
- [x] `map build --steps` and `sh.utils.parse_record`, for builds run as
      jobs by shamash-server
- [x] Needs naturedynamics 1.5 and shamash-orogen 0.6.0

### 2026.9.0

- [x] `map build` replaces `build.sh` and `export.sh`: one Python build
      (tectonics, refresh, terrain, climate, erosion, hydrology, deserts,
      networks, export, georeference, QGIS, Blender) with no shell, and
      `--layers` for the fast tail, which skips QGIS and Blender when nothing
      they read changed. `map init` and `map refresh` delete the old scripts
- [x] Shape a new DEM or build on the existing one: `terrain.fresh` and
      `terrain.clip`, a new DEM clipped to an area with sea level outside
- [x] Every map.yml setting declares a description, the unit map.yml
      stores it in, a plausible span or domain and, where they apply, choices
      or preset values (`sh.services.cartography.setting_field`); fields and
      computed values declare plausible spans, domains and bands
      (`field_span`, `property_span`, `property_band`), and
      `photosynthesis_type` its choices
- [x] `sh.utils.reference_bodies`: the planets and the large moons, mass
      and density from the NASA fact sheets
- [x] Each pipeline step has one test (`missing`, `output`), shared with
      shamash-gui; deleting a mapped body unmaps it, and `map refresh` names a
      listed body the world lacks
- [x] A moon's apparent size seen from its planet uses its orbit; map.yml's
      replace retries on Windows like the world file's
- [x] Needs shamash-orogen 0.5.0 (`dem.build(fresh=)`, and a DEM coarser
      than the climate grid sampled instead of binned)

### 2026.8.0

- [x] Six climate settings in map.yml's `climate` section beside
      `resolution`: `itcz_reach`, `dry_damping`, `rainfall`, `humidity`,
      `inland_scale` and `mixed_layer`, settable with `shamash map set` and shown
      as sliders on shamash-gui's climate page. Each is range-checked, and
      climate.json records what a run used
- [x] Needs shamash-orogen 0.4.0, whose default climate changed: dry land runs
      hotter, and the rain belt follows the sun to the Hadley edge. Rebuild a
      project's climate and everything after it to pick that up

### 2026.7.1

- [x] `map plates` changes nothing in the project until the generation has
      succeeded. A raise in the computation used to leave phase 1 with no
      `plates.gpkg` (the drawing recoverable only as `plates.gpkg.bak`) and a
      `seed/` holding nothing but a fresh `plates.json`
- [x] `map.yml` records `refreshed.world`, the SHA-256 of world.yml as it stood
      when the layers were drawn, written by `map init` and by every `map refresh`.
      shamash-gui's "world changed" marker reads it; it used to compare world.yml's
      mtime against build.sh's, which `_write_script` does not rewrite when its text
      is unchanged, so the marker never cleared. A project written before this has
      no record and reads as changed until its first refresh

### 2026.7.0

The sample Earth and Moon leave the package, and plates tile the globe at
every resolution.

- [x] The sample rasters are no longer package data: the wheel is 18 MB
      smaller, and `map init` on the seed world downloads them once from the
      `samples-v1` release of the repository, checks them against the release's
      `.sha256` and keeps them in `$XDG_CACHE_HOME/shamash/samples`
      (`%LOCALAPPDATA%` on Windows). Nothing is unpacked before the hash
      matches, so a half-written set cannot pass for a complete one
- [x] `SHAMASH_SAMPLES` points at an unpacked copy instead, for a machine
      that may not reach the network; a source checkout uses its own
      `data/sample` without asking. `SampleDataError` names every failure
- [x] `ATTRIBUTION.md` stays in the package, because shamash-gui's About
      page shows the credits and may not trigger a download to do it
- [x] `scripts/pack_sample_data.sh` builds the release asset and its
      `.sha256`; `scripts/build_sample_data.sh` still rebuilds the rasters
- [x] Plates tile the globe at a resolution that is not exact in binary.
      At 3.6 deg they covered 3.8% of it and the continents 1.7%; at 0.7 deg,
      0.3% and nothing. Requires shamash-orogen 0.3.1
- [x] shamash-core, shamash-orogen, shamash-server and the shamash-gui
      executables share one repository since 2026-10-21, each in its own
      directory with its own version and release tags

### 2026.6.0

Generated plates, world editing, hydrology, erosion, deserts and networks:
everything shamash-gui drives.

- [x] A `Tectonics` model: a body's mantle convection from its size, core,
      age and radiogenic heat, by boundary-layer scaling anchored on Earth
      (Rayleigh number, heat flux, plate speed, convection degree), and whether
      its lithosphere breaks into plates (mobile lid) or holds (stagnant lid)
- [x] `shamash map plates`: phase 1's plates and continents generated from
      it through shamash-orogen, editable in QGIS like a drawing
- [x] Plate motion as `direction`, `speed` and `spin` on each plate instead
      of arrows; old drawings with arrows migrate once
- [x] World files edited in place: `set`, `delete` (with `--cascade`),
      `solve` (one input moved until a planet's mean temperature is a target)
      and `new --empty`, text-patched so hand-written files keep their layout
- [x] Fields may declare a range: `albedo_bond` is 0 to 1,
      `greenhouse_effect` above 0 and at most 1
- [x] `shamash map set`: a body's settings in map.yml, comments kept
- [x] `shamash map hydrology`: lakes, salt flats and Strahler-ordered rivers
      from the DEM and the climate, linked into the water channel
- [x] `shamash map erosion` (opt-in): rivers and glaciers carving the
      terrain, the climate rebuilt on the result
- [x] `shamash map deserts`: sand seas and dune crests in arid climates
- [x] `shamash map networks`: cities by suitability and Zipf sizes, fixed
      cities drawn in QGIS, roads and sea lanes, objects by recipe, night lights
- [x] Terrain, erosion, hydrology, deserts and networks can run inside one
      feature of `<id>/areas.gpkg` (`area` in map.yml, `--area` for one run)
- [x] `setup.sh` becomes `build.sh`, every step announcing itself as
      `[i/n]`
- [x] Windows: an unchanged `build.sh` is not rewritten under the running
      bash, a world file held open is retried, stdin from NUL is no terminal
- [x] Requires naturedynamics 1.4 (`geophysics/convection.py`) and
      shamash-orogen 0.3

### 2026.5.1

- [x] The tectonics, terrain and climate code carries no comments and no
      docstrings, like the rest of shamash-core since 2026-10-09; behaviour is
      that of 2026.5.0 (`shamash -p` byte-identical in every format)

### 2026.5.0

Tectonics, terrain and climate, and the 2026.4.1 work that was never tagged on its own.

- [x] `shamash map tectonics`: plates, motion arrows and continents drawn in
      QGIS (`<id>/tectonics/plates.gpkg`, created by `build_project.py`) become
      Euler rotations (and a GPlates rotation file); shamash-orogen reconstructs
      them every `step` Myr
- [x] The reconstruction comes back as a QGIS layer group and a locked
      `shamash: tectonics` guide layer in each Inkscape template
- [x] One command: `map tectonics` runs the reconstruction in-process;
      neither GPlates, pygplates nor a second Python is needed (pygplates did
      the reconstruction until 2026-10-16)
- [x] Chainable snapshots: `map next-snapshot` starts the next drawing from the latest
      snapshot's present (overlaps resolved, continents merged)
- [x] Valid lon/lat output for plates crossing the antimeridian or covering
      a pole; plate areas are conserved to 0.002% over ea's 200 Myr, where
      pygplates lost up to 0.1% at the antimeridian
- [x] Requires naturedynamics 1.3 (`geophysics/plate_kinematics.py`,
      `astrophysics/insolation.py`) and shamash-orogen 0.2.0, both on PyPI
- [x] Heuristic DEM from plate interactions (convergent/divergent/transform
      boundaries, age-depth seafloor): `shamash map terrain`, through
      shamash-orogen, 0.1 deg by default, into QGIS and the height channel
- [x] Commands renamed to say what they do: `shamash new PATH` replaces
      `-i`, `map refresh` replaces `map grid` and `map layers`, `map georef` is
      `map georeference`; map actions default to the current directory, and a
      bare `shamash` prints its usage
- [x] Climate from that DEM: `shamash map climate`, shamash-orogen's seasonal
      energy balance model with Hadley cells scaled by rotation and heuristic
      rain, Köppen-Geiger classes into QGIS; seconds per body, any OS. On Earth
      it gets 65% of land cells' main class right against Beck et al. 2018
      (ExoPlaSim was tried first and needs gfortran, Linux, and models no CH4)
- [x] Climate: wind-driven ocean currents (Stommel gyres, western boundary
      currents, coastal upwelling) carry the sea's heat; London's class is right now

- [x] The seed world's map project starts from a sample Earth and Moon (NASA,
      NOAA, Natural Earth), linked into the templates and credited in
      `ATTRIBUTION.md`; `scripts/build_sample_data.sh` rebuilds it
- [x] `build.sh` beside `map.yml` regenerates every derived file in one go, through
      the same shamash that wrote it
- [x] A planet's template shows each moon's ground track, the path of the
      point directly beneath it over the Blender loop, on a locked layer
- [x] Every body gets a Blender camera that turns with it, placed per body in
      `map.yml` (`camera: {lat, lon, distance}`)
- [x] An observer scene per body: someone standing on it (`map.yml`
      `observer: {lat, lon, azimuth}`, eye height from `height_observer`, new
      and optional on `Moon`) watching one of its days, under a physical sky,
      sunlight reddened through the air and a pale daytime moon
- [x] Also from naturedynamics 1.3: `air_mass`, `DRY_AIR_COMPOSITION`, and
      `beer_lambert_transmission` fixed for air masses other than 1
- [x] `shamash map georef` warns about a `map.png` with nothing on it: an
      unpainted template, or a different copy of `map.svg` painted than the one
      `export.sh` reads
- [x] Oceans come from height: a body with `ocean: true` in `map.yml` (by
      default, one with an atmosphere) is sea in Blender wherever its height is
      at or below sea level, so unpainted ground is ocean and land is what you
      raise. The water channel now only adds lakes above sea level.

### 2026.4.0

Maps: everything from a paintable template to an animated Blender scene.

- [x] `services/terrestrial/` is now `services/cartography/`:
      `TerrestrialService` became `CartographyService`, `sh.services.terrestrial`
      became `sh.services.cartography`. No alias is kept; `crs` output is
      byte-identical. shamash-server needs the same rename when it moves its pin.
- [x] `sh.services.cartography` always names the module's exports. It used
      to come back as the bare subpackage once anything had touched
      `CartographyService` first (a latent bug since 2026.3.0, when it was
      `terrestrial`).
- [x] `Planet.axial_tilt` (optional), and the `tropic_latitude` and
      `polar_circle_latitude` it gives; `Orbit.raan` is an optional field (it was
      a `NotImplementedError` stub); `Atmosphere.scale_height` is computed
- [x] `shamash map init|grid`: a map project directory with an
      equirectangular Inkscape template per body, whose locked grid layer
      shamash owns and redraws while leaving every other layer alone
- [x] Channel layers (height, water, night, clouds), `shamash map layers`,
      and an emitted `export.sh` that exports the colour map without the grid
      and one PNG per channel through Inkscape; height in metres, 16-bit, sea
      level snapped to a grey step
- [x] `shamash map georef`: world file + `.aux.xml` for every exported PNG,
      sized from the PNG itself, height with Scale/Offset for GDAL/QGIS
- [x] `shamash map qgis`: the data and a PyQGIS script that build one QGIS
      project per body on its own CRS, registering every projection as a
      user CRS
- [x] `shamash map blender`: the planet system at its vernal equinox, true
      scale, physically lit and eye-adapted, with atmosphere, bump, ocean glint,
      night lights and clouds, animated over one orbit of the outermost moon in
      240 frames keyed from Kepler's equation
- [x] Requires naturedynamics 1.2 (`astrophysics/orbital.py`,
      `scale_height`, `srgb_to_linear`)

### 2026.3.1

- [x] `crs` argument mistakes are typed: an unknown projection, or a polar
      projection given a central meridian, raises `InvalidProjectionError`
      instead of a bare `ValueError`, so shamash-server can answer them with a
      422 rather than a 500. The CLI behaves as before.

### 2026.3.0

- [x] A terrestrial service and the `crs` verb
  - `services/terrestrial/` is the home for anything on a body's surface.
    First in: WKT2 coordinate reference systems for any entity with a
    radius — geographic, equirectangular, polar stereographic, sinusoidal,
    Mollweide and transverse Mercator — mirroring the IAU 2015 definitions
    PROJ ships.
  - A sphere for now: a rotational ellipsoid needs a flattening model, and
    the simple homogeneous one gets Earth wrong (1/232 against 1/298).
  - Tested against PROJ itself through pyproj (a dev-only dependency):
    every CRS parses, and known points land where the closed-form
    projection says they must.

### 2026.2.0

- [x] Split the project into repositories
  - This repo becomes **shamash-core**: the engine and the CLI, published
    on PyPI as `shamash-core`. The import name and the command stay
    `shamash`.
  - The HTTP layer moved to **shamash-server** and the frontend to
    **shamash-web**, both dockerized; the marimo notebooks to a private
    experiments repo. `shamash-api` is gone from this package.
  - The property docs moved _into_ the package
    (`src/shamash/docs/properties/`), next to the descriptions they expand
    on, so a page and its description change in one commit. The coverage
    test moved with them and now checks both directions, the Settings
    pages and the sidebar — it used to check only that entity descriptions
    had a page, and skipped itself in any install without the frontend.
  - `describe_entities`/`describe_config` moved from `api/schemas.py` to
    `sh.utils`: they read only the models.
  - MIT licensed, in all three public repos.
  - Dependencies cut to what the engine imports: `pyyaml`, `rich`,
    `naturedynamics`. `numpy`/`scipy`/`matplotlib` arrive through
    `naturedynamics`, which declares them itself.

### 2026.1.2

- [x] Bring back a test suite — `make test`, stdlib `unittest`, ~1 s
  - It loads the real seed world and asserts what comes out, rather than
    mocking collaborators: the physics is a pure function of `default.yml`,
    so running it _is_ the test. Most of it is a transcription of numbers
    `CLAUDE.md` already presented as regression baselines — Sol at 1.000
    RSol / 5770.8 K / G2.9, Earth habitability 1.000, `#B3F49A`,
    magnetopause 9.52 R⊕ — which described a suite nobody had written down.
  - 70 tests over the physics anchors, the loader's round-trips and error
    taxonomy, `god.scope()` isolation under 8 threads, the HTTP contracts
    (since moved to shamash-server's suite), the CLI, and the `create`
    verb's parent rules.
  - Mutation-probed while being written, which is the only reason to trust
    it: feeding `Star.radius` kilograms fails 6 tests, dropping
    `FACTOR_FLOOR` fails the hostile-world test, removing the
    `Planet.moons` backref fails the tidal one.
  - `make test-packaging` is separate (~15 s): it builds a wheel and runs
    the CLI and the API from it with no source tree in sight.
- [x] Two bugs the suite found before it was finished
  - `create Moon sol` ran the orbit cascade _before_ discovering a Star
    cannot host a moon, so it created an orbit and then refused — leaving
    it behind in a world the caller was told nothing had been added to.
    Legality is now decided first, so a refusal costs nothing.
  - `create` asked its questions before validating `--set` names and the
    `--id`, so a typo was reported only after you had answered three
    prompts. Both are checked up front now.
- [x] Corrected numbers the docs stated but the code did not produce
  - `magnetosphere.py` documented Earth's magnetopause at 9.6 planetary
    radii and the bow shock at 12.5, in five places including user-facing
    text mirrored into the docs site. The code computes 9.52 and 12.37.

### 2026.1.1

- [x] Output formats for the CLI — `-f yaml|json|csv`
  - Notation moved out of both the codec and the HTTP layer into
    `services/world/formats.py`, so there is one YAML dumper call and one
    JSON dumper call in the codebase and the CLI and API cannot drift.
    `-p` and `-e` are byte-identical per format; `shamash -f json -p` is
    byte-identical to `GET /v1/world/default`.
  - csv is the flat view — one row per scalar, the same shape shamash-web's
    matrix tab shows — and is one-way.
  - `Worldloader.loads` now parses a root-level `{` as JSON. PyYAML follows
    YAML 1.1, where `5e-05` without a dot is a _string_, so the app could not
    read back a file it had just written with `-f json -e`.
- [x] CLI verbs — `shamash create <Type> <parent_id>`
  - `cli.py` grows subparsers and a `VERBS` map; flags work on either side of
    the verb. `-w` names the file the verb modifies.
  - What can host what is declared per relationship as `parent_needs` — what
    the child reads off its parent — never as a table of types. The refusal
    message is assembled from the models, so it follows them: the day a Moon
    can compute a `surface_temperature`, moon atmospheres start working with
    nothing to update.
  - Services never prompt. They call `self.ask(questions)`; the CLI injects
    `InteractionService.ask` and everything else gets `refuse_to_ask`, which
    raises a 422 carrying the questions — a service reading stdin would block
    a uvicorn worker forever, and `world:create-orbit` runs the same code.
  - `--set` and `--answer` make a create fully scriptable; with nothing left
    to ask it needs no terminal at all.

### 2026.1.0

- [x] Docker, and a React web frontend — both now live in their own repos,
      [shamash-server](https://codeberg.org/schobernoise/shamash-server) and
      [shamash-web](https://codeberg.org/schobernoise/shamash-web), together with
      their design notes.
- [x] Atmospheric `sky_color` — the colour of the sky from the ground
  - Single-scattered starlight through the Rayleigh column, von Kries adapted
    to the local star. Earth reads `#788CC4`; a 90 atm column washes out to
    near-white, which is what a saturated column should do.

### 2026.0.4

- [x] Stateless HTTP API (FastAPI), so a web frontend can do what `-w` does —
      now [shamash-server](https://codeberg.org/schobernoise/shamash-server). What
      it needed from the engine stayed here:
  - [x] Phase 0: make the package survive outside its source checkout
    - [x] Resolve version/name/description without reading `pyproject.toml` at import
    - [x] Ship `data/default.yml` as declared package data
    - [x] Stop the exporter crashing on optional fields a world leaves out
    - [x] Validate a world file's units against the dimension the field declares
    - [x] Log normal conditions at DEBUG instead of ERROR
  - [x] Request-scoped `god` registry (`contextvars`)
  - [x] `Worldloader.loads`/`load_data`/`to_dict` seams, JSON and YAML in/out
  - [x] Console entry point `shamash`

### v2026.0.3

- [x] Refactor and Introduce Atmospheric model
  - Maybe even in naturedynamics, taking atmospheric models from omniastro
- [x] Introduce Plant Color and Biosphere Module
  - Based on Star and Atmosphere
- [x] Geomagnetic Dynamics/ Solarmagnetic Dynamics
- [x] Make Habitability not true or false but a probability scale, taking into account:
  - Class of the Star and Brightness
  - Calculation Method relative habitability to how far the planet is away

### v2026.0.2

Settled on name for project: shamash.

- [x] Rename Project
- [x] Refactor export/import handling
  - do not use pprint, but format in cli as well
  - use flag for cli dump
- [x] Unify Units handling, refactor bad claude code
  - Every function should have their units as metadata with them - decorators?
  - Distances in space are AU/Parsecs/Lightyears
- [x] Fix main_star_apparent_size=<error: division by zero>
- [x] Improve logging
  - [x] Add a flag to write to a log file
- [x] Star Class Calculation
- [x] Add Star Classes as Enums, maybe directly into naturedynamics
- [x] Fix Hillsphere Calculation and Inner/Outer Moon Zone Error
- [x] Also push naturedynamics when pushing worldcreator
  - As of 2026-09-01 naturedynamics is no longer a submodule; it lives at
    `~/Dev/projects/naturedynamics` and is installed into the venv.
  - Release Versioning and Cycle ?
- [x] Add Horizon Distance
- [x] Add proper error handling
- [x] Add a flag to init a new world yaml file
  - `shamash init new_world`
- [x] Add Flag to point to yaml world file
- [x] Make color calculation refined and add Hexcolor support

### v2026.0.1

Finally, first working version finished, shamash.

### Backlog

- [ ] Relief and ocean floor carried from one tectonics phase to the next
- [ ] Climate: monsoons
- [ ] A Windows-native counterpart to `build.sh`/`export.sh`
- [ ] Add Habitable Zone Shift Factor for planets, to shift habitable zone bonds,
  - regarding how many greenhouse gases exist
  - Axial Tilt
  - Orbital Period
- [ ] Make Apparent Brightness, etc a function that can be calculated at any given point of the orbit.
- [ ] Add LSol as Unit for Luminosity
- [ ] Change ASol to AU
- [ ] Decide what log level a _caller's_ mistake deserves
  - `AppError` logs at ERROR on construction. Over HTTP every 422 is the
    client's bad world, not a server incident, so a busy API fills the error
    log with things no operator can act on — but the same exception from the
    CLI, against a world file you just edited, is worth an ERROR. One class,
    two contexts; Phase 0 already established `log_level=` as the mechanism.
- [x] Containerise — done under 2026.1.0 above, once unblocked on
      2026-09-01 by the package no longer reading `pyproject.toml` at import,
      shipping its seed world as package data, and running (CLI and API both)
      from a wheel with no source tree.
- [x] `make venv` pins `--python 3.13` while the venv in use is 3.14.6
  - Pinned to 3.14, what everything is verified on. It also gained `--seed`:
    without pip in the venv, `make install` could not run on a fresh one.
    And its `uv pip install -r requirements.txt` now names `venv/bin/python`:
    uv looks for `.venv` or an activated env, so it failed unless `venv` was
    activated.

## Licence

Copyright (C) 2026 Fabian Schober. Free software under the [GNU Affero General Public License, version 3 or later](LICENSE).

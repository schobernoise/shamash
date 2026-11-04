# Tutorial: a planet with two moons and a full map

This walks through shamash-gui from an empty folder to a finished map: a star, a planet with a core, an atmosphere and plate tectonics, two moons, and the generated terrain, climate, rivers, deserts and cities, ready to open in QGIS, Inkscape and Blender. It follows the order the pipeline needs. Where the window does not yet tell you the next step itself, this tutorial does.

The example world is *kaelis* (the star), *tarn* (the planet), *ira* and *osk* (its moons). Use your own names. The steps were tried in this order on the development version after 0.2.0 (`main`, 2026-11-03); the full build took about nine minutes on a desktop PC.

## What you need

- `shamash-gui` and `shamash`, the two executables, in one folder.
- Inkscape, QGIS and Blender in their default install folders. shamash finds them by itself.
- An empty folder for the world.

One habit helps throughout: **after every change, wait until the progress bar under the log says `done`**. Once the planet is mapped (step 8), each save brings the map layers, the Inkscape export, the QGIS projects and the Blender scene up to date by itself. That takes from a quarter of a minute (a change to a field, which rebuilds only the Blender scene) to about a minute and a half (a repainted map, which also rebuilds the QGIS projects), and buttons stay grey until it ends. There is no refresh button to remember.

## The quick way: New World Wizard

On the home page, open the empty folder and press **new world**; **New World Wizard** is selected. Press **start**. One page holds the star, the planet (with its orbit distance, tilt and core), its atmosphere and tectonics, and an optional biosphere and magnetosphere, every field filled in with Sol's and Earth's values and a bar showing where it sits among real bodies. Press **add moon** twice: each moon starts from the Moon, the second farther out than the first. Change the ids and values you want (*kaelis*, *tarn*, *ira*, *osk*, and the numbers from steps 2 to 7 below); everything after a field core refuses reads *waits for …*, and the planet's line names what the plates still need. **create world** writes world.yml, maps the planet and generates its plates; wait for `done`, then continue with step 10, *Build everything*.

Steps 1 to 9 below are the same world built by hand, which shows what each piece is.

## 1. A world

1. On the home page, type or paste the folder's path into the path field and press Enter, or press **browse**.
2. An empty folder shows *○ no world here yet* and one button: **new world**.
3. Select **empty** and press **create world**. You land in the Object Manager, which says *The world is empty: add a star first.*

## 2. The star

1. Press **add object…**. The page opens on the type **Star**.
2. Type an id (*kaelis*), its **mass** in solar masses (0.9) and its **current_age** in billions of years (4.2), then press **create**.

The star's computed values appear under its fields, and the strip above them now shows the star with its habitable zone shaded. For this star the zone runs from 0.79 to 1.14 ASol: the planet goes in there.

## 3. The planet

1. Press **add object…**, choose the type **Planet** and **on** *kaelis*. Every required field is shown at once, each with its unit and a bar under it that shows where the value sits among real planets.
2. Fill them in: mass 1.1 (Earth masses), density 5500, albedo_bond 0.3, greenhouse_effect 0.62, height_observer 1.8, rotation_period 26, subsolar_longitude 0. Two of them trip people up:
   - **density is in kg/m³**, not g/cm³: Earth is 5514. If you type 5.5, the bar fills solid, which means *outside the plausible range*. Hover over a bar to read it.
   - **greenhouse_effect** is an emissivity: lower is warmer. Earth is 0.615, and 1.0 means no greenhouse at all.
3. Press **create**. The page scrolls to a new field at the bottom, *Orbit semi_major_axis (ASol)*, with the cursor in it. Type 0.82 and press **create** again.

**Check the temperature now.** In the planet's computed values, **surface_temperature** has a bar with a darker band for liquid water at 1 atm. At 0.82 ASol tarn sits at 289 K, inside it. At 0.95 ASol, still inside the habitable zone, it is 268 K and the whole climate comes out frozen (a global mean of −4.7 °C). The habitable zone is only a guide: the temperature bar is what counts. To change the distance, select *orbit_1* in the Object Manager, type a new **semi_major_axis**, watch the dot move in the strip and the temperature follow, and press **save**.

## 4. The planet's core and tilt

Two things the plates and the map need are not asked when you create the planet. Select *tarn* in the Object Manager and fill in:

- **core_mass_fraction** 32.5, **core_density** 10900, **core_liquid_fraction** 96 (Earth's values, in percent and kg/m³). The plates in step 9 are generated from the planet's interior, and without these the Tectonics page says *add tarn's core_mass_fraction, core_density, core_liquid_fraction to generate them*.
- **axial_tilt** 23 (degrees). Without it the map has no tropics or polar circles, and the log reminds you on every rebuild.

Press **save** and wait for `done`.

## 5. The atmosphere

The climate, and everything after it, needs one.

1. Press **add object…**, choose **Atmosphere** on *tarn*.
2. **atm_composition** is typed as name=number pairs in percent: `o_2=21, co_2=0.04`. Nitrogen fills the rest by itself.
3. **atmospheric_pressure** is in atmospheres: 1.
4. Press **create**.

The planet's **habitability** turns from 0 to a real value, since an atmosphere was what limited it.

## 6. Plate tectonics

The plates are generated from it. Without it, the Tectonics page says *add a Tectonics companion on tarn to generate them*.

1. Press **add object…**, choose **Tectonics** on *tarn*. It has no required fields: its defaults are Earth's.
2. Press **create**.

## 7. Two moons

1. Select *tarn* in the Object Manager and press **add child…**. The page opens on **Moon** on *tarn*.
2. Fill in **mass** in Moon masses (0.5), **density** in kg/m³ (3300; the Moon is 3344), and the two albedos (0.12 each). Press **create**.
3. As for the planet, the page scrolls to *Orbit semi_major_axis*, now in **km**. Type 300000 and press **create**.
4. Repeat for the second moon (*osk*: mass 0.05, density 2000, albedos 0.1, at 120000 km). It asks one more thing: *'tarn' already has 1 orbit(s): orbit_2 (ira). How should the new orbit fit in?* Choose **keep orbit_2 and add the new orbit alongside**. The other choice, *move orbit_2 to the new values and put the new body on it too*, would put both moons on one orbit.

The strip shows two ticks under the planet, one per moon.

## 8. Map the planet

1. Go back to the home page (Esc). It shows *□ world, no map yet* and the button **map a body**.
2. Press **map a body**, keep *tarn* (its moons come along) and press **map this body**.

The home page reads *● mapped: tarn, ira, osk*, and the rest of the keys along the bottom light up. Right after mapping, shamash exports the new templates and builds the QGIS projects and the Blender scene by itself; wait for `done`.

From here on, the keys along the bottom show each page's state, and the inverted key, together with the line under each pipeline page's heading, says where to go next. Press a key, or its F-key, to open its page.

## 9. Generate the plates

1. Open **Simulate Tectonics** (F4). The line under the heading says *start here: Simulate Tectonics*, and the line under it what is still missing, if anything (step 4 or step 6).
2. Press **generate plate layout** and wait for `done`. The phase line then reads *seeded ✓*, and the line *next: Simulate Tectonics: ready to run*. You do not need to press **reconstruct latest phase**: the build does it.

## 10. Build everything

1. Open **Generate World Map** and press **build everything**. The button turns light and asks to be pressed again: *Rebuilds the QGIS projects and scene.blend from scratch: keep your own work in separate files.* Press it again.
2. The progress bar counts through the fourteen steps (`[3/14] build the terrain`, …). The terrain takes most of the time, about five minutes at the default resolution of 0.1°; the whole build about nine.

While it runs, the log shows inverted lines like *ERROR 1: map.png, band 1: Failed to compute statistics*. They come from QGIS reading the still-unpainted map and are harmless. A real failure ends the build with *build everything failed* in the progress bar.

The build runs inside shamash: it needs no Git Bash, and Inkscape, QGIS and Blender are started directly.

## 11. Look at it

When the progress bar says *done: build everything*, every page's line reads *everything is built*, and the pages report what came out. For tarn:

- **Shape Topography**: *DEM built*, with the time.
- **Simulate Climate Zones**: the global mean temperature and a Köppen map.
- **Erosion, Rivers & Deserts**: about 5500 river stretches and 2200 lakes, and 15 sand seas. Erosion is off until you give it a duration.
- **Draw Networks**: 100 cities with highways, roads, tracks and sea lanes between them.

On the home page the three cards now say *● built*: **open QGIS** for the data layers and the plates, **open Inkscape** to paint the map (save, and the export follows by itself), **open Blender** for the system and the view from the ground.

## Where to go from here

- Paint the surface in Inkscape and save: the export, QGIS and Blender pick it up by themselves.
- Each pipeline page runs its own step with its own settings, in the order of the keys. After a change upstream, the keys further along turn `~` (stale) until you rerun them.
- The About page has the guide and the sources of every model.

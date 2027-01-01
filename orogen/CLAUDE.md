# CLAUDE.md

shamash-orogen: algorithms that turn a plate-tectonic history into terrain,
started 2026-10-15 as stage 2 of shamash-core's `feature/tectonics` branch (its
CLAUDE.md has the tectonics conventions this builds on). Meant to grow into a
collection of such algorithms.

## Status (2026-11-04)

Released as 0.3.0 (2026-10-20): `plates`, the hydrology modules, `erosion` (with an AOI), `deserts`, `suitability`, `settlements`, `networks` and `lights`; since 2026-10-20 dem, erosion, hydrology, deserts and settlements take an `area` (see *Areas*). shamash-core's main needs them, so orogen 0.3 goes out before core 2026.6.0 (naturedynamics 1.4 first). gui's CLAUDE.md had the cross-package handoff (gui/ removed 2026-11-20; see `git log -- gui`). 0.3.1 (2026-10-31) is the `plates.cell_boxes` fix under *Cell boxes must share their edges exactly* alone. 0.4.0 (2026-11-02) is the climate work of 2026-10-31 and 2026-11-01: dry land runs hotter, the rain belt reaches the Hadley edge, and six constants became `TUNING` settings recorded in climate.json. The default climate's output changed, and shamash-core 2026.8.0 needs `build(settings=)`. 0.5.0 (2026-11-04): `dem.build(fresh=)` (and `--fresh`) builds a new DEM that blends into `sea_level()` instead of the previous one, and `climate.sampled` gives each grid cell the DEM cell it lies in when the DEM is coarser than the grid (the sample Earth at 1° had no roads); shamash-core 2026.9.0 needs `fresh=`. 0.6.0 (2026-11-19): `plates.generate(wells=)`, see *Convection wells*; shamash-core needs it. 0.7.0 (2026-11-20): `texture`, see *Texture*; shamash-core 2026.11.0 needs it. 0.8.0 (2026-12-09, with desktop 0.4.2): round 0.4's terrain: the crust riding the plates (`crust.py`, Tectonics writes `next/crust.npz`), ranges grown from uplift (`growth.py`), the warped coast and kept lakes, `relief.png`, Köppen per DEM cell, the texture redrawn, folds, plateaus, uplands, sags and volcanoes, rain and dry plateaus (`rain.py`), lower-crust flow, Erosion keeping dry and desert basins, `progress=` on every slow build, and the needle and pole fixes of the reconstruction; shamash-core 2026.12.0 needs it, and a snapshot built before needs Tectonics again. 0.9.0 (2026-12-12, with desktop 0.4.6): drawings read in longitude/latitude and checked, plates fitted to drawn continents (`fitting.fit`), the reverse run (`drawn`), image import and Pillow for every PNG, one Hadley cell below a 5 K contrast, many small continents kept fast and on their plates, `phase.merged_land`, AGPL-3.0-or-later; shamash-core 2026.13.0 needs it. 0.10.0 (2026-12-16, with desktop 0.4.7): motion for still plates (`plates.given_motion`), continents keep their `PLATEID1`, a moment between frames (`reconstruction.moment`, `frame`); shamash-core 2026.14.0 needs it. 0.11.0 (2026-12-17, during round 0.4.8): threads for Perlin noise and nearest lookups (rc.1), the texture's plant colour (`vegetated`, rc.7); shamash-core's main needs it. 0.11.1 (2026-12-17): the boreal forest takes the plant colour too (`plant_coloured`). 0.11.2 (2026-12-17, with desktop 0.4.8): Erosion on a body with no basin (the hothouse preset, its oceans boiled off) failed in `erosion.spilled`: `numpy.bincount` gives int64 for an empty input, which an in-place `/=` cannot hold; it divides into a new array now. 0.9.0 (rounds 0.4.3 and 0.4.4, unreleased): *Imported drawings*, *Fitted plates*, *The reverse run*, *Imported textures* (Pillow), *Many small continents*, `UNIFORM_CONTRAST`, the texture without an ocean, and *PNGs through Pillow* with `dem.imported`; core needs `dem.imported_from`.

## Who built a snapshot (2026-12-11, shamash 0.4.4-rc.6)

Answer 152a in Obsidian "2026-12-10 shamash 0.4.4": `reconstruction.build` writes `reconstructed/orogen.json`, `{"orogen": <version>}` (`BUILT_BY`, `version()` from the distribution's metadata), before `next/plates.geojson`. `built_by(directory)` reads it back, None for a snapshot built before. Core's Earth template rebuilds its snapshots when the installed orogen did not build them all. A snapshot rebuilt by 0.9.0 is byte-identical to the shipped one in all 899 files; the version read is the installed metadata's, so an editable install must be reinstalled after a bump (it read 0.7.0 and 0.8.0 until then).

## PNGs through Pillow (2026-12-11, shamash 0.4.4-rc.5, 0.9.0)

Answer 136a in Obsidian "2026-12-10 shamash 0.4.4": `grid.write_png` and `read_png_rows` go through Pillow instead of writing and reading unfiltered rows by hand. The pixels are the same, the files are not: Pillow picks a filter per row and compresses at `compress_level` 6 (3 since 0.4.10 rc.8). On the 10000 × 5000 ETOPO DEM, dem.png is 62.9 MB against 86.4 MB unfiltered, written in 7.2 s against 2.3 s (level 9: 62.7 MB in 13.1 s); reading takes 0.8 s.

- **`PNG_MODES`** maps (bit depth, colour type) to the Pillow modes it may read as: 8-bit grey `L`, 16-bit grey `I;16B` or `I;16`, RGBA. A file of another mode is refused naming the file, as before.
- **Read with `PngImagePlugin.PngImageFile`, not `Image.open`** (`opened_without_size_limit`): `Image.open` refuses anything above `Image.MAX_IMAGE_PIXELS` with a `DecompressionBombError`, which a 20000 × 10000 8-bit file (200 M px) exceeds; the plugin class skips that check. Imported textures still go through `Image.open` and its limit (*Imported textures*).
- **A row's width comes from the array**: `Grid._write_png` wrote the grid's width into the header for any array, which an array narrower than the grid made into a file Pillow refuses ("not enough image data"); core's erosion test caught it.
- **Checked**: nine files of rc443p and earth2022 (dem, dem_8bit, volcanoes, relief, water, texture, night, suitability) read to identical arrays by the old reader and the new, round trips exact, files 10–45 % smaller; core's suite passes (464 tests).
- **`dem.imported(heights, grid, out, elevation, radius, source)`** writes a DEM made elsewhere (dem.png, dem_8bit.png, relief.png, dem.json with `imported`: the source), and **`imported_from(out)`** gives the source or None; core keeps such a DEM (its CLAUDE.md, *An imported DEM*). The Earth template writes ETOPO with it.

## Nearest points on the sphere, rivers on coarse grids, slow rotation (2026-12-28, shamash 0.4.10 rc.5)

Answers 419b, 444b and 445a in Obsidian "2026-12-28 shamash 0.4.10 plan".

- **`grid.nearest_index`** finds the nearest point with scipy's `cKDTree` on unit vectors (`rotation.unit`), used by `Grid.nearest` and `crust.py`. The STRtree before picked the nearest in the lon/lat plane, over 50 km off on 9 % of the globe near the poles; now the largest error against a brute-force search is 0.2 m. 2.4 s for 6.5 M cells at 0.1°. scipy is a dependency since then (444b). **The same seed gives other terrain, mostly above 75°, and other city sites.**
- **`orogeny.nearest`** takes the side of a boundary on the sphere too; with the exact nearest point the old lon/lat formula put up to 17 % of the cells above 85° on the wrong side.
- **`suitability.river_points(path, spacing)`** segmentizes the river lines to the grid's resolution. Their vertices are one hydrology cell apart, so on the finer grid roads are planned on, rivers had gaps and no boats ran: 0 → 38 river routes on a 1° project, unconnected cities 8 → 2; a 0.1° project stayed byte-identical (measured before the nearest-point change, which moves the cities).
- **`climate.diffusion`**: no more transport below Earth's rotation rate (Kaspi & Showman 2015, section 3.1). Williams & Kasting's 1/Ω² made a slow planet uniform: at 240 h the tropics were 0.6 K warmer than the poles, now 44.3 K. Earth stays byte-identical.
- **`ocean.capped_rotation`** (rc.6, answer 452a) keeps the gyres and the upwelling at Earth's rotation rate for slower planets, with the planet's sign: without inertia Stommel's gyres grew with the length of the day (838 Sv and 12 m/s at 5832 h, now 4.1 Sv and 0.06 m/s; that planet's contrast 21.8 → 45.7 K). Earth stays byte-identical. The cap has no source of its own.

## The same maps, faster (2026-12-31, shamash 0.4.10 rc.8)

Answers 459a, 460a, 461a and 467a in Obsidian "2026-12-29 shamash 0.4.10-rc.8 plan". scipy's compiled routines (minimum spanning tree, breadth-first order, sparse product) are in use since then, which extends 358; own compiled kernels are still out. Terrain at 0.1° went from 331 to 140 s (`jungletest11`), every output byte for byte the same.

- **`depressions.flood` visits only what can be raised**: 2–26 % of the land in the 0.1° DEMs tested. `below_passes` finds those cells first, after Cordonnier, Bovy & Braun 2019: `steepest_descent` and `basins` label every cell with the pit it drains to (pointer jumping), the sea being the last pit; `basin_passes` is the graph of the lowest passes between basins; `lowest_passes` takes its minimum spanning tree and, by pointer jumping again, the highest pass on each basin's way to the sea. A cell below that level is raised. Then the old loop runs from the rims around those cells. Parallel edges between two basins stay in the matrix, so it is built as CSR by hand: from coordinates scipy would sum them.
- **Why the result is the same, ties included**: the old loop took cells off its heap exactly in the order (height, index), since everything it pushed was higher than the current level. So a cell that is not raised only matters where it borders a raised one, and starting from the rims in the same order gives the same labels and spill cells. A cell exactly at its level counts as low only when no neighbour reaches it from below. What is left is a cell just above the pass that the `EPSILON` gradient climbs over: `reached(cell, now)` says whether the old loop had already closed it when the heap was at `now`. Without that case one flood changed 8846 cells by up to 2.3 m.
- **It refuses a land mask that is not `heights > 0`** (460a): with land at or below 0 m, or NaN, the graph would silently give another map. All three callers mean exactly that by land.
- **`noise.perlin`** hashes each axis' two lattice lines once instead of each of the eight corners; `orogeny` finds the folds' two noise fields once instead of once per kind; `growth` averages the constant uplift once.
- **`grid.ringed`** is a field with one row and column of neighbours around it, so `drainage.receivers` compares slices instead of index arrays; `box_mean` uses slices too. `Grid.neighbour(dr, dc, cells)` takes only some cells.
- **`climate.interpolator`** is a sparse matrix with four weights per row, in the order the sum had before: bit-identical, the last rain step at 0.25° 20 instead of 75 s. A climate that turns NaN stops with an error in that orbit: the sparse interpolator passes NaN on, where the old one failed on it.
- **`texture.build`** paints its chunks in threads, `CHUNK` 32 rows instead of 256: with eight threads 256 rows took 4 GB, 32 stay at 1 GB. Progress still counts in order.
- **PNGs at `compress_level` 3** (467a): the 10 000 px DEM is written in 5.4 instead of 12.6 s and 4 % larger, the relief 15 %, the generated texture 20 %, `water.png` and `night.png` about twice, under 2 MB. The pixels are the same.
- **Not taken**: `networks.flood` with scipy's dijkstra (1.5 s a build, harder to read), `rain.shadow` (0.5 s per Terrain).
- **Checked**: 10 341 random grids with ties and `EPSILON`-sized steps against the old flood, receivers, levels and wetness, none differ; the climate's files after 6 orbits on eight worlds; the whole chain from Terrain to Texture on `rc5final` and Terrain on `jungletest11`. An odd number of columns (only the `orogen` command allows it, e.g. 1.6°) floods a little differently from before: across a pole the neighbour relation is not symmetric there. The graph's row starts are cast to int32 because scipy 1.17's `minimum_spanning_tree` takes nothing else. Checked on Windows before the 0.4.10 release: one Terrain build gave the same files as on Linux (Fabian). Not checked on macOS.

## Locked planets, dry worlds (2027-01-02, shamash 0.4.11 rc.7)

Answers 510a, 511a, 512a and 514c in Obsidian "2027-01-01 shamash 0.4.11". Changes the maps of every world without a sea; with a sea and without `subsolar` the files are byte-identical, except frozen worlds with a Bond albedo above 0.6: `HIGHEST_OPEN_ALBEDO` 0.99 caps their open albedo, which ran to 188 or ended the run.

- **`subsolar` in planet.json makes a planet locked**: [latitude, longitude, flux] per step, written by core below 0.01 days a year. `spin_up` then lights each cell by `facing()`, the cosine of its distance from that point, and nothing on the night side.
- **`LOCKED_DIFFUSION` 1.5** W/m2/K instead of `EARTH_DIFFUSION`, times `moist`, without the rotation term and without `ZONAL_SHARE`. Fitted to TRAPPIST-1 e in Haqq-Misra 2026 (https://doi.org/10.33232/001c.165290), on both sides; ours gives 197 to 301 K at 4°. The paper's own number belongs to a model without moisture and gave 83 °C under the star on the test Earth (510b).
- **Wind and rain**: `towards_star()` replaces the cells, ITCZ and storm tracks: the surface wind blows to `mean_star_point()`, `rain_belt()` is a bell around it, `LOCKED_RAIN_WIDTH` 40°, a guess without a source (511a; at 4°, 20, 40 and 60° give the land 569, 1057 and 1406 mm). climate.json has no Hadley width, gradient, contrast or cells, and `itcz_reach` does nothing.
- **Spin-up**: starts at `LOCKED_START` 300 K, or at the body's own mean when that is warmer (thick air never got there in 200 orbits), since with `ICE_ALBEDO` 0.6 the same planet can end warm or frozen (512a). Years shorter than Earth's take Earth-year steps (`STEADY_YEAR`) until settled, then their own. A step is at most `LONGEST_STEP` (0.3 s per J/m2/K, fitted) times the air's heat capacity: with longer ones, air of 0.1 bar and less over sea ice swung for all 200 orbits and the map came out up to 17 K too warm. At most `LOCKED_MAX_ORBITS` 200; the test worlds with a sea needed 47 to 140.
- **Without a sea, locked or not, heat is lost by e sigma T^4** (514c): `radiated()` solves each step by Newton's method. The global mean is then no longer the body's own. Earth without its sea at 4°, at sea level: 13.7 → 9.3 °C, with a hundredth of its air 13.7 → 1.2; a Venus-like 92 bar world stays the same. Locked in that thin air the hottest ground is 161 °C, 246 with the linear law.
- **Test Earth, 30 day year, locked, 1°**: mean 12.8 °C, 52 under the star, −72 at the coldest place of the night side, 1100 mm, 71 orbits, 41 s.
- **Known**: no clouds under the star, no loss of air to frost. A sea under 0.02 bar or less, or a locked year as long as Earth's in thin air, still doesn't settle (the log says so). Without a sea, radiation and transport are solved one after the other, so locked dry worlds with long years run too cold: 2.5 K at 365 days and 1 bar, 0.3 K at 30 days.

## Polar snow (2027-01-01, shamash 0.4.11 rc.2)

Answers 486a and 487a in Obsidian "2027-01-01 shamash 0.4.11". Changes maps: rain only, the temperatures are byte-identical.

- **`STORM_TAIL` 1.5**: the last storm track of each hemisphere fades towards the pole over 1.5 of its cell's width; towards the equator, and for every other track, `STORM_WIDTH` 0.4 stays. Fitted to measured snow, not taken from a paper.
- **`inflow`**, returned by `circulate()` and read by `precipitation()` instead of the winds: the surface winds, but in thermally direct cells poleward of the Hadley cell with the north–south part turned, so the moisture comes from the equator's side. The surface wind there blows out of the dry polar interior.
- **Earth at 1°** (the Earth template, before → after; real): Antarctica north of 82° S 7 → 74 mm (171, Palerme et al. 2014, https://doi.org/10.5194/tc-8-1577-2014), its plateau above 2250 m 3 → 31 (36, same), 55–80° N 172 → 453 (596, Behrangi et al. 2016, https://doi.org/10.1002/2015JD024546), the globe 1024 → 1086 (983). Beck et al. 58.1 → **61.7 %** by area, D 47.5 → 64.0, the others within half a point.
- **The price**: Yakutsk 136 → 614 mm (about 240, recalled). Rebuilt worlds get most of their generated cities in new places.
- **Set aside**: a higher floor for `MOISTURE_LIMITS` (0.15). It added 0.1 point on Earth and gave a world at -54 °C almost four times its rain; without it 37 → 47 mm at 5°. `rainfall` stays 3.7 (487a).
- A world with one cell per hemisphere, or without an ocean, is byte-identical.

## A mean stop for the climate, roads without detours, erosion without rain (2026-12-31, shamash 0.4.10 rc.8)

Answers 462a, 463a, 464a and 472a in Obsidian "2026-12-29 shamash 0.4.10-rc.8 plan". These change maps.

- **`climate.CONVERGED` is 0.005 K of the area-weighted mean change**, not 0.05 K of the largest one. A few cells at the ice edge flip from orbit to orbit forever, so about half the builds in Fabian's test folder ran all 60 orbits and reported not settled. At 1°: Earth 46 → 23 orbits, `rc5final` 60 → 24, `rc406` 60 → 16, `eatest3` 31 → 21, with 0.3–0.6 % of land in another Köppen class; Earth's agreement with Beck et al. stays at 58.1 %. Sea ice can come out up to a fifth thinner, since it still grows at the new stop. **Rebuilt worlds get other cities**: one shifted draw moves all later ones. Not cured: a colder Earth (90 % sunlight) at 5° and years of about 50 days or less are unfinished at 60 orbits under either rule; 60 days is the edge (at 5° one world settled after 50 orbits before and does not now, Earth settles under neither). 0.003 K (462b) needs 1–5 orbits more.
- **No start from a coarse climate**: it saved 8–10 s at 1° for about 80 lines, and the sea ice then depended on the coarse grid.
- **`networks.without_detours`**, after `classified`: the greedy spanner of Althöfer et al. 1993. Lanes and highways stay; the other roads, cheapest first, are kept only if the way over the roads kept so far takes more than `DETOUR` 1.3 times as long. Length −15 to −40 % on six worlds, travel weighted by traffic 0.3–0.9 % longer, no city loses its connection. The classes come from the traffic before it (464a), so it changes no highway and no night lights, but 1–3 of a world's busiest roads are not highways. At 1.0 only roads that save nobody any time would go (−10 to −24 %). The list is returned reversed, so QGIS draws highways over tracks.
- **Erosion without rain**: where no water flows, `area / water` was infinite and `inf / inf` gave NaN, which the PNG wrote as the lowest height: 99.99 % of the land of a boiled-dry world sank to −11 200 m while the step reported success (in 0.12.0 too). `step()` erodes only where `water > 0`; hillslope diffusion still smooths the slopes. `rc5final`'s files are the same with and without it.

## Threads for noise and nearest lookups (2026-12-16, shamash 0.4.8 rc.1)

Answers 357, 360 and 369 in Obsidian "2026-12-16 shamash 0.4.8": a full build of the seed Earth at 0.1° was profiled step by step (cProfile, on Windows; the table is in that note). Terrain took 939 of 1367 s, of it Perlin noise 367 s, shapely's `STRtree.query_nearest` 228 s and `depressions.flood` 144 s. No compiled kernels and no GPU for now (358); the stdlib's threads instead, since numpy and shapely release the GIL in their array work.

- **`grid.threaded(function, items, size)`** maps a function over consecutive slices of `size` in a `ThreadPoolExecutor` of `WORKERS` (`os.process_cpu_count()`) and returns the results in slice order, so the concatenated output is the serial one byte for byte. It always gives at least one slice, so an empty input comes back as one empty result.
- **`noise.on_sphere`** runs `fbm` per `CHUNK` of 25 000 points (was 500 000) in threads. Most of the gain is the chunk size itself: at 0.1°, fbm over the globe took 43 s in 500 000-point chunks, 19 s in 25 000 serially (the temporaries stay in cache) and 11 s in threads.
- **`Grid.nearest`** and **`crust.nearest_index`** queried the STRtree per 100 000 cells in threads (12.1 → 3.7 s on 6.5 M cells against 200 000 points); replaced in 0.4.10 rc.5.
- **Checked**: two fresh projects (`D:\Dev\shamashtest\rc481a` old code, `rc481b` new; seed Earth, Terrain 0.1°, the rest default) built through every step from Plates to Networks: all 143 files hash the same except the JSON's `seconds` and step timings and the project's own path. Terrain 907 → 428 s, the other steps unchanged (Erosion 204 / 205, Climate 63 / 64, Networks 18 / 14). 20 cores.
- `flood` stays a single-threaded Python loop, since a priority queue is sequential; since 0.4.10 rc.8 it visits only the cells that can be raised (*The same maps, faster*).

## Phases and snapshots

A *phase* is a motion over time: one directory that `reconstruct` turns from its
`plates.gpkg` (or `seed/`) into frames under `reconstructed/`. A *snapshot* is a
fixed point in time, the planet at the end of a phase. orogen works in phases and
keeps the word in its code (`phase.py`, the `phase` argument); shamash-core names
the directories after snapshots since 2026-12-05: `<body>/tectonics/temp` while a
phase is drawn, then `<body>/tectonics/<body>-<years>`, the star's age at the
snapshot. Never call reconstruction frames snapshots here. Since core's rc.8 (2026-12-15) a snapshot is any moment of a
phase, `<body>/snapshots/<body>-<years>`, written by `reconstruction.moment`.

## Structure

- **One module per algorithm** (`seafloor.py`, `history.py`, ...), each with one
  CLI verb in `cli.py`'s `VERBS` map. A new algorithm is a module plus a verb.
- **Two shared modules only**: `grid.py` (the lon/lat grid: cell centres,
  `rasterise` via shapely's vectorised `contains_xy`, exact `cell_boxes`, the
  wrapping `box_mean`, ESRI ASCII output) and
  `phase.py` (reading a shamash-core phase directory). Nothing else is shared;
  don't add a utils module. Algorithm modules may use each other
  (`reconstruction` uses `rotation`, `tiling` and `ridges`; `tiling.parts` and
  `surface_fraction` are used throughout).
- **numpy, scipy, shapely and Pillow, nothing else.** No GDAL, QGIS or pygplates. shamash-core
  depends on it and imports it: `orogen.reconstruction.build` from
  `map tectonics`, `orogen.dem.build` from `map terrain`,
  `orogen.plates.generate` from `map plates`, `orogen.hydrology.build` from
  `map hydrology`, `orogen.erosion.build` from `map erosion`,
  `orogen.deserts.build` from `map deserts`, `orogen.settlements.build`,
  `orogen.networks.build` and `orogen.lights.build` from `map networks`. Installed editable into shamash-core's venv.
- **No comments and no docstrings** (since 2026-10-16, as in shamash-core): a
  source is cited as a comment above the function that uses it; everything
  the docstrings and `#:` notes said is under *Details by module* below, the
  place for new notes too. Help text (argparse) is not a comment.
- No test suite: verify by running against a real phase and looking at the
  grids in QGIS (or rendered offscreen with PyQGIS, `/usr/bin/python3` on Arch).

## Input

A phase directory as shamash-core writes it: `gplates/tectonics.json` (duration,
step, polar limit, every plate's pole and angle), `gplates/{plates,continents}.geojson`
(the drawing, densified to 1°; `reconstruct` reads these), `reconstructed/{plates,continents}_<t>Ma.geojson` (valid lon/lat
polygons within ±180, already wrapped), `next/plates.geojson` (the present with
gaps shared along ridges). Plates are keyed by `PLATEID1`.

## What the first run (ea, phase 1, 19 plates, 200 Myr) established

- **Timing**: seafloor 0.7 s at 0.5°, 2.9 s at 0.1°; history 2.9 s at 0.5°, 70 s
  at 0.1° (19 plates × 21 snapshots rasterised). History stays coarse; only the
  final composition runs at 0.1°.
- **Overlay results can be GeometryCollections** (polygons plus stray edge
  lines), whose `.boundary` is `None`; `seafloor.polygonal()` keeps the
  polygons.
- **Known limits**: distances are planar lon/lat, so ridges near a pole fan out
  in a star; ridges in a gap cut by the antimeridian are found per side; ocean
  floor older than the phase is one flat age.
- **Steps 3–5 (boundaries, orogeny, dem), and what the renders taught**:
  - Kinds of boundary must not *add*: a collision on a cordillera on an arc
    stacked to 13.8 km. Uplift takes the highest kind, depressions the
    deepest; each kind is its own nearest-sample field.
  - Raw per-sample classification flickers: the kind near a threshold
    (dashed trenches), the shortening between neighbours (straight steps in
    the plateaus), and an arc's overriding side when the seafloor ages on
    both sides are close (trench drawn as bars across the line).
    `boundaries.smoothed` takes the window majority kind, the majority side,
    and the mean shortening along each line merged with `line_merge`;
    `orogeny.blurred` (50 km, twice, wrapping at ±180) removes the seams where
    the nearest sample jumps to another line.
  - Perlin fbm spreads only ~0.15 and ridged noise centres at ~0.64:
    `noise.on_sphere` standardises both, so `ROUGHNESS` is metres of
    standard deviation. Negative lattice coordinates must go float → int64 →
    uint64; float → uint64 directly is undefined.
  - Coast distance with an unlimited reach made the nearest-point search
    scan every point: 17 s of 23 at 0.5°. `COAST_REACH` 2500 km gave
    byte-identical output in 6 s.
  - **Offscreen PyQGIS renders: keep references to the layers.**
    `QgsMapSettings` holds them weakly, and layers built inline came out
    blank whenever the garbage collector ran first. Pseudocolour shaders
    also need explicit classification min/max.
- **Shelf width by margin type** (2026-11-10, `dem.shelf_width`): one 100 km shelf became 31 km within `ACTIVE_REACH` (300 km) of a subduction, arc or collision sample and 88 km beyond twice it (Harris et al. 2014's means). On lesse's phase 1 at 0.1 deg: continents and all sea beyond 300 km from the coast are byte-identical (the old slope ended at 300, the new passive one at 288). Of the coastal sea within 88 km, 16.5% is active, 15.1% ramped and 68.3% passive, and sea shallower than 130 m falls from 17.0 to 15.1% of the sea. **The coastline moves on active margins**: where boundary relief had lifted the old, wider shelf above sea level (up to +1800 m, 100 km offshore), the steeper base drops it back to sea. DEM land falls from 35.7 to 34.4% of the area against a `continental_fraction` of 30%, so the gap under *Generated plates* narrows. Harris's slope widths (46 / 36 km, against our `SLOPE_WIDTH` 200) are not adopted.
- **ESRI ASCII is for the spike**: 50 MB at 0.1°. The DEM goes out as a 16-bit
  PNG with georeferencing, shamash-core's height-channel format.

## The reconstruction (2026-10-16), replacing pygplates

`reconstruction.py` is `build_tectonics.py`'s flow moved here from shamash-core
(`tiling.py` and `ridges.py` are its sliver, report and next-phase halves,
unchanged); `rotation.py` is new and replaces pygplates. What running it on ea
established:

- **Cut, turn, follow, close, join.** Pieces of 30° (`CELL`) are far smaller
  than a hemisphere, so each turned ring winds around a pole 0 or ±360°; one
  that winds is closed through the pole on its inside, which its orientation in
  the drawing plane gives (rotations keep it). A point-in-polygon test for the
  pole was the first attempt and failed exactly when the pole lay on a ring.
- **`NUDGE`**: an edge turned within its own great circle's plane passes
  exactly over a pole, where longitude is undefined. An arrow along a meridian
  does it to every meridian edge, the CELL cuts included: shamash-core's
  fixture hit it at once. Every rotation is composed with 1e-6° about a generic
  axis; edges passing close by are split (`WIDEST_STEP` 2°) until followed.
- **`WIDEST_STEP` 2°, not 90°**: near a pole a straight lon/lat segment between
  turned vertices is far from the great circle; a box turned over the pole lost
  0.47% of its area at 90°.
- **`JOIN_GRID`**: joined exactly, neighbouring pieces left cracks (their
  shared vertices differ in the last bits): 64 holes in ea's 0 Ma plates, and
  `boundaries` classified a crack as a 4700 km collision across a plate. Snap
  rounding on 1e-9° closes them; `tiling.parts` fills holes under `SLIVER`.
  What stays is the 0.01° polar-limit hole, carried with its plate.
- **Against pygplates on ea**: overlap = gap at 0 Ma (24.26%; pygplates
  24.26/24.33), plate areas conserved to 0.0014% over 200 Myr (pygplates
  lost up to 0.095%, at the antimeridian), per-snapshot symmetric difference
  ≤ 0.165%, all of it ground pygplates dropped. 4 s against 3.4 s.
- **The DEM is sensitive to that difference**: 1% of cells moved by more than
  500 m, though the boundaries matched to 99.9% within 0.5°. 1.3% of samples
  changed kind at a threshold and 1.7% flipped their overriding side, and a
  flipped side moves a trench and its arc by 100–300 km. A robustness gap in
  `boundaries.smoothed`, not a reconstruction error.
- `ridges.ridged` rounds its seeds to 6 decimals, not 9: seeds 1e-9° apart
  made GEOS build self-intersecting Voronoi cells.

## The climate model (2026-10-16)

`climate.py` replaced ExoPlaSim for shamash (gfortran, Linux, ~7.5 min per ea
orbit, no CH4 in its radiation; ea froze at every CO2 share). What
calibrating it on Earth established (sample Earth heights, the seed world's
parameters, against Beck et al. 2018's 0.5 deg map regridded to 1 deg by
majority; the scratch scripts are not kept):

- **Outgoing radiation must be linear, not e sigma T^4.** (Only with a sea: since 2027-01-02 worlds without one use e sigma T^4, see *Locked planets, dry worlds*.) The blackbody slope
  (3.35 W/m2/K for Earth) is too stiff: seasons and the equator-to-pole
  gradient came out far too small. Linearised about the body's own
  equilibrium T0 with `WATER_VAPOUR_FEEDBACK` 0.62 (North et al.'s 2.09) on
  ocean worlds, the global sea-level mean is T0 exactly, i.e. the body's own
  `surface_temperature`.
- **Transport is moist and anisotropic.** Plain diffusion gives the P2
  profile: 7 C at 40 deg against Earth's 13. Diffusing moist static energy
  (Hwang & Frierson 2010) multiplies D by up to 3.5 in the tropics; it is
  refactored once per orbit from the last orbit's temperatures. Isotropic
  mixing smoothed land-sea contrast over sqrt(D/B) ~ 3000 km, so Yakutsk
  swung 22 K a year (real 58): `ZONAL_SHARE` 0.1. Land heat capacity hardly
  mattered.
- **Winds turn with Coriolis per hemisphere** (u = sign(lat) sign(v)), so
  trades crossing a displaced ITCZ become westerly, as a monsoon's do.
- **The score is not the target.** Lower D kept raising the Köppen agreement
  (71% at D 0.1) while the tropics reached 33 C and 80 N -48 C; D 0.2 keeps
  the zonal means near Earth's (27 C at the equator, 23 at 20 deg) at 65%
  per cell, which is 52% by area - see 2026-10-31.
- **Calibrated constants**: `EARTH_DIFFUSION` 0.2, `ZONAL_SHARE` 0.1,
  `EARTH_GRADIENT` 0.203 (what gives Earth 30 deg Hadley cells; 0.166 since
  the sea ice of 2026-11-10, see *Sea ice*), `rainfall`
  3.7 (1003 mm a year), `STORM_WIDTH` 0.4 (wider wets the subtropics,
  narrower dries the mid-latitudes: B against C).
  `ITCZ_REACH` 0.65 was one of these, recorded as "at 0.8 the ITCZ sat on
  the Sahara's heat low"; that does not reproduce, and it is 1.0 since
  2026-11-01 (see *Letting the rain belt reach its own Hadley edge*).
- **Known errors on Earth**: west coasts too cold (London 2 C, real 11: no
  advection of ocean warmth), no Indian monsoon (Mumbai 170 mm, real 2400),
  Arctic land summers too cold (EF where Beck has ET and Dfc), Amazon and
  Congo half as wet as they are. By reference class: A 52%, B 49%, C 49%,
  D 30%, E 99%. Superseded in part by 2026-10-31: the wetness damping
  moves these to A 56, B 50, C 47, D 40, E 97 and 56% by area.
- `koppen.classify` is vectorised; on 20 000 random cells it agreed with the
  spike's per-cell version everywhere, across 30 classes.
- **Timing**: Earth 10 s at 1 deg, 21 orbits to settle; ea 7.5 s, 13 orbits.

## Surface wetness, and the monsoon it does not buy (2026-10-31, `climate.py`)

The reference map and the scoring script are in the repo now
(`scripts/fetch_koppen.sh`, `scripts/score_koppen.py`), so the numbers
above are reproducible and the ones below are comparable. What chasing the
missing monsoon established:

- **The 65% above is per cell, not by area.** The model's cells shrink
  towards the poles, and 10 207 of its 21 733 land cells sit poleward of
  60 deg, where it scores 84% by calling almost everything E. The same run
  is 52.3% area-weighted against 63.3% per cell. The per-class figures
  above are area-weighted, so that list mixes the two metrics. Quote the
  area-weighted number; the scorer prints both.
- **Dry land must shed heat without evaporating, so it runs hotter.**
  Damping the radiative slope by `DRY_DAMPING` 0.5 where `carried()`'s
  humidity is low (Byrne & O'Gorman 2013,
  https://doi.org/10.1175/JCLI-D-12-00262.1) took the hottest land cell
  from 31.6 C to 35.1 C, near Earth's ~35, and the score from 52.3% to
  55.9% by area: A 56.0, B 50.2, C 46.6, D 40.0, E 96.6. Tamanrasset
  BWk -> BWh, London Cfc -> Cfb, both Beck's. Calibrated on that hottest
  cell, not on the score, which keeps rising as the constant falls (56.6%
  at 0.4) - the same trap as D.
- **A damping that varies in space needs its covariance subtracted.**
  Normalising the mean damping is not enough: the global balance breaks by
  exactly cov(B, T - T0), since diffusion and `conserved()` do not move
  the global mean. `imbalance()` removes it in closed form and is
  identically zero for a uniform B, so `DRY_DAMPING` 1.0 reproduces the
  2026-10-16 model byte for byte. An analytic offset that ignored
  transport left +0.97 K; an integrating controller was exact but shifted
  the baseline and cost 37 orbits.
- **Weighting the ITCZ by moist static energy makes it worse, measurably.**
  The plausible fix for the monsoon - a theta_e-weighted `convergence_line`
  so that a wet heat low outranks a dry one - scored 47.7-48.5% at every
  softmax scale from 2 to 20, with A collapsing to 25-29% and Manaus going
  Aw 1423 mm to BWh 92 mm. The reason is structural: `carried()` is a
  fetch-decay field, 1.00 over sea and 0.33-0.42 over land, so theta_e
  always prefers the ocean and pulls the line off every continent (the
  Amazon's July line 3.9 -> 14.0 N). It is gone.
- **The wind follows the ITCZ line, so the rain cannot be fixed by the
  wind.** `circulate()` derives wind direction from latitude relative to
  that line and nothing else, and at `ITCZ_REACH` 0.65 the line reaches
  only 5.9 N over India in July, where a monsoon trough sits near 25 N.
  July's 20-30 N land-sea contrast is +2.5 K with the wetness damping
  (+1.2 before) against a real ~+5. Where the line is allowed to go is the
  open question; see 2026-11-01.
- **The 6.3 K/km lapse freezes the Tibetan plateau, and that is a real
  bug** - but not the monsoon's cause. Surface temperature is sea level
  minus `LAPSE_SHARE` 0.65 of the dry adiabat, then the `LAND_ICE` ramp, so
  30-36 N / 80-95 E (mean 5014 m) comes out 96-99% ice-covered in July at
  -10.7 C, where Lhasa at 3650 m is +16 C with no snow; 214 land cells
  between 20 and 40 N averaging 4711 m are over half frozen. Observed
  *surface* lapse rates over terrain are 4.1-4.5 K/km (Minder, Mote &
  Lundquist 2010, https://doi.org/10.1029/2009JD013493), i.e. a share near
  0.45, not the free-air 0.65. Scanned in process: 0.55 gives Tibet -3.6 C
  and 36% ice, 0.45 gives +2.1 C and none; the overall score stays flat
  (56.1%, 55.8%) because A gains what E loses, and Beck genuinely has ET
  up there. Not changed, for two reasons: `runoff.py` (snowmelt) and
  `erosion.py` (glaciers) read the same constant and were calibrated with
  it, so one constant is serving both a free-air and a surface lapse rate
  and the fix is to split it; and northern India is 26.0 C against the
  Arabian Sea's 28.2 C even with the plateau bare, so the contrast stays
  inverted either way.
- **Timing claims from this session are not trustworthy and none are
  recorded.** The machine's load varied enough that the same unchanged
  code measured 43.0 s and 54.2 s in interleaved runs. The wetness damping
  measured 46.0 s and 43.7 s at 18-19 orbits against 25, i.e. no
  detectable cost, but the 10 s above is from a quieter machine and is
  what to compare against in future.

## Letting the rain belt reach its own Hadley edge (2026-11-01, `climate.py`)

`ITCZ_REACH` 0.65 was throttling the seasonal march of the convergence
line, and the reason recorded for it - "at 0.8 the ITCZ sat on the Sahara's
heat low" - does not reproduce. At 1.0 Tamanrasset is `BWh`, which is what
Beck has, and B loses 1.7 points, not the desert.

- **What the throttle cost was every continental monsoon.** The line
  reached 10.4 N over India's longitude; at 1.0 it reaches 25.2 N in month
  4 and Kolkata goes from 118 to 628 mm a year. 55.9 -> 57.4% by area,
  66.0 -> 67.2% per cell: A 56.0 -> 59.0, B 50.2 -> 48.5, C 46.6 -> 52.2,
  D 40.0 -> 43.7, E 96.6 unchanged. Tamanrasset 185 -> 244 mm, Manaus
  1691 -> 1393. 23 orbits.
- **The wind was never the missing piece.** A thermal low built after
  Lindzen & Nigam 1987,
  https://doi.org/10.1175/1520-0469(1987)044%3C2418:OTROSS%3E2.0.CO;2 -
  pressure anomaly from the departure of temperature from its zonal mean,
  then a linear-drag Ekman solve whose drag follows from the existing
  `CROSS_ISOBAR` (5.95e-5 /s, a 4.7 h timescale) - reversed the Indian and
  Australian winds correctly on the first try (Kolkata July 3 N, January
  224 SW) and still scored 2.1 points worse than reach alone. It is not in
  the code. Untapered variants never converged, hitting `MAX_ORBITS` at
  56.5 m/s, because the balance goes geostrophic at high latitudes.
- **Moisture convergence was measured and left out.** -div(qV) after
  Trenberth & Guillemot 1995,
  https://doi.org/10.1175/1520-0442(1995)008%3C2255:EOTGAM%3E2.0.CO;2,
  degrades monotonically above a gain of ~0.05 and always costs B: +0.7
  points for 6 points of B and a `BSh` Sahara, in ~40 lines. Its one real
  win is the Amazon, which reach alone makes worse, so it belongs to that
  error and not to this one.
- **Still wrong at Kolkata, and worth knowing why.** It classifies `Csa`,
  not `Aw`: the modelled wet season is 2 months where the real one is 5,
  so the driest warm-half month is 4 mm and Koppen's dry-summer criterion
  fires. And its coldest month is 7.7 C against a real 19, so it could not
  be an A climate whatever the rain did - that is the "winters too cold"
  error reaching the subtropics, not this work.
- **An instrumentation warning.** `build()` unpacks
  `land_share, height = regrid(...)`. Several in-process probes during this
  work unpacked it backwards and fed land fraction, 0 to 1, where metres
  belong; every conclusion drawn from them was wrong and had to be
  retracted. Scored runs through `build()` were unaffected. Check the
  order when probing.

## Climate tuning as settings (2026-11-01)

Six of the constants are not facts about physics but choices about the world,
so they left the module and became `TUNING`, a dict `build()` merges whatever
it is given over (`{key: float(given.get(key, default)) ...}`, the same shape
as shamash-core's `placement()`). shamash-core carries them as map.yml's
`climate` section beside `resolution`, which puts them on shamash-gui's
climate page for free - `SettingsForm` builds its rows from
`PLACEMENTS[section]` - and `orogen climate ... --set itcz_reach=0.65`
reproduces any tuned run from the CLI.

| key | default | what it decides |
| --- | --- | --- |
| `itcz_reach` | 1.0 | how far the rain belt follows the sun, as a share of the Hadley width |
| `dry_damping` | 0.5 | how much hotter dry land runs than wet; 1.0 is off |
| `rainfall` | 3.7 | mm/day, the global rainfall scale |
| `humidity` | 0.8 | the relative humidity the moist diffusion assumes |
| `inland_scale` | 3000.0 | km over which air loses its moisture inland |
| `mixed_layer` | 50.0 | m of ocean taking part in the seasonal cycle |

- **Threading follows the shape already in the file**: `planet` is passed
  whole where several of its values are wanted, a single value as a scalar
  where one is (as `departure(..., radius)` and `convergence_line(...,
  hadley)` already did). So `settings` reaches `spin_up` and `precipitation`,
  and a bare float reaches `diffusion`/`moist`, `damped`, `circulate`/
  `convergence_line` and `carried`.
- `OCEAN_HEAT_CAPACITY` could not survive a per-run mixed layer, being
  `MIXED_LAYER * 4.18e6`. It is `WATER_HEAT_CAPACITY` now and the product is
  formed at its one use site.
- **`climate.json` records `settings`**, as erosion.json always has. These
  knobs invalidate hydrology, erosion, deserts and networks the way
  `erosion.duration` does, so a run has to say what it was built with.
  Since 0.4.11-rc.4 it also holds `change_k`, how far the cells' orbit means
  still moved in the last orbit (K, area-weighted); it understates what is left
  to the settled climate.
- **The default run is byte-identical**: koppen.asc, precipitation_mm.asc,
  the three temperature grids and the wind GeoJSON all hash the same as
  before the change, which is what says the threading changed no arithmetic.
- Each was then measured alone on the sample Earth at 1 deg, against Beck et
  al. 2018 (57.4% by area at the defaults): `itcz_reach` 0.65 gives 55.9%
  and Kolkata 120 mm, reproducing the pre-2026-11-01 model exactly;
  `dry_damping` 1.0 gives 53.1% and 12.36 C, the no-feedback mean;
  `rainfall` 5.0 56.5%; `inland_scale` 1500 54.4%; `mixed_layer` 100 52.9%.
- **`humidity` 0.6 scores 59.9%, 2.5 points above the default**, which is a
  larger gain than anything the 2026-11-01 monsoon work found. Not adopted:
  0.8 is a physical value for Earth's near-surface air and lowering it works
  by weakening the poleward moist transport, which is the `EARTH_DIFFUSION`
  0.1 trap in another guise (the score rises while the zonal means leave
  Earth's). It wants measuring against the zonal means, not the score.

## High obliquity: poles warmer than the tropics (2026-11-04, `climate.py`)

Above an axial tilt of about 54 deg the poles get more sunlight over a year than the equator, so the annual-mean temperature runs warmer at the poles. `circulate` scales the Hadley width with the equator-to-pole gradient (Held and Hou, see *The climate model*), which then turns negative: the width came out 0 and `90 / hadley` raised `ZeroDivisionError`, which shamash-gui showed as "simulate climate failed: division by zero" (Fabian's test world lesse, tilt 60.4 deg, at 5 deg resolution: tropics 284.3 K, poles 288.5 K over the year, gradient -0.015). Decided with Fabian: a gradient at or below zero gives one cell per hemisphere reaching the pole (width 90 deg, `cells_per_hemisphere` 1) and prints one warning naming the gradient; nothing changes for a positive gradient. `circulate` returns its `gradient` and `build` warns once from the final state (it first printed from `circulate`, once per spin-up orbit: 60 times on lesse); climate.json records `annual_gradient`, and shamash-core's ClimateService logs a WARNING from it, since orogen's prints never reach shamash-gui's log. The reading behind it, strong seasonal cells reaching high latitudes, is ours of Ferreira, Marshall, O'Gorman and Seager 2014, *Climate at high-obliquity*, Icarus 243, 236-248, https://doi.org/10.1016/j.icarus.2014.09.015 (DOI and bibliographic data checked through Crossref; the text was not reachable, so the content is unverified). A model driven by the seasonal gradient instead was the alternative, set aside because it would change every planet's climate and need a new calibration. lesse's climate then builds but reports `converged: False` within its orbit budget, which is left as it is. Test: core's `test_climate.HighObliquity` (the seed Earth tilted to 60.4 deg gives width 90, one cell, the warning printed exactly once and a negative `annual_gradient`); the old line fails it with the `ZeroDivisionError`.

The other end (2026-11-28): a tiny positive gradient gives a Hadley width near zero, and when no latitude row lies within `itcz_reach` x that width, `convergence_line` took the maximum of an empty band ("zero-size array to reduction operation maximum"). Seen on rasputinium's Earth, which has Jupiter's mass and radius on purpose (Fabian): about 2040 K everywhere, the equator 0.0034 K warmer than the poles, width 0.008 deg on a 1 deg grid. Decided with Fabian: `circulate` raises a `ValueError` naming itcz_reach, the width, the grid and the gradient, and nothing is built; clamping was set aside. It would also have made `pairs` about 5600.

**Revised 2026-12-04** (Fabian, after the error stopped his own warmed planet: 0.05 K, width 0.08 deg at 1 and 0.25 deg): a nearly uniform planet now builds. When the Held–Hou width falls below `MIN_HADLEY` (1 deg), or no latitude row lies within `itcz_reach` × the width, `circulate` uses one cell per hemisphere reaching the pole, the same rule as for a gradient at or below zero. It returns `uniform` and `contrast` (tropics − poles, K). `build` prints one warning from the final state, and climate.json's summary records `nearly_uniform` and `equator_pole_contrast_k`, from which core's ClimateService logs a WARNING. The floor doesn't depend on resolution, so 0.25 deg grids don't get hundreds of cells either. Held–Hou gives a Jupiter-sized seed Earth 3.9 deg and 23 cells, which the floor leaves alone. The `ValueError` remains only for an `itcz_reach` so small that even 90 deg holds no row. Tests: core's `test_climate.NearlyUniform`.

**Revised 2026-12-11** (round 0.4.4, rc.3, answer 105): a thick atmosphere evens the planet out to a contrast of 0.0001–3.2 K while its Held–Hou width can still exceed 1 deg, which gave the Venus analogue 23 cells of 4 deg per hemisphere. `UNIFORM_CONTRAST` (5 K) joins the rule: a tropics − poles contrast below it also gives one cell per hemisphere. Normal worlds measured on the five presets and the seed Earth have contrasts of 23 K and more, so nothing changes for them.

**A texture without an ocean** (2026-12-11, round 0.4.4, rc.3, answer 113): `texture.painted` took every cell below 0 m for sea and never read planet.json's `ocean`, so a world whose oceans boiled off was painted with blue seas. With `ocean` false every cell is land now and the basins get the climate's ground colour. Seen on the Hothouse preset's preview.

## Sea ice (2026-11-06, finished 2026-11-10, `climate.py`)

Step 1's check (*Checked against Artifexian's rules*) found Arctic summers that never thaw: frozen sea kept its 50 m mixed layer's heat capacity, so the Arctic Ocean had no seasons. Sea ice is now an enthalpy state after Wagner & Eisenman 2015 (cited at `sea_ice()`; equations from their `sea_ice_EBM_WE15.py`, paper text unread):

- **The state**: each sea cell keeps an enthalpy E relative to `SEA_FREEZING` (-1.8 C). Below 0 it is ice of thickness -E / `ICE_LATENT_HEAT`, conducting heat up at `ICE_CONDUCTIVITY` / thickness and melted from below by `OCEAN_UNDER_ICE_FLUX`, its surface held at or below freezing. Currents and upwelling move open water only. The land snow ramp `LAND_ICE` is unchanged; the old sea ramp (-2 to -12 C) is gone.
- **Binary cover did not converge** (`250f122`, pushed unfinished on 2026-11-06): about 150 ice-edge cells flipped every orbit, a period-2 cycle of up to 0.5 K. A step trace of the worst cell (59.5 S) showed why. The step in which open water crosses freezing turns that whole step's loss into ice: open water loses ~80 MJ/m2 a step at 50 m of capacity, covered sea ~6 at the air column's. So the first ice was 1 cm in one orbit and 37 cm in the next, depending only on where in the step the crossing fell.
- **The fix is a cover continuous in E**: `ice_cover()` = clip(-E / (`ICE_LATENT_HEAT` `ICE_CLOSING`), 0, 1), after Hibler 1979's lead-closing thickness (cited there). The cell's heat capacity (refactored at month boundaries, ~530 times a run) and its albedo share are blended by it. `sea_ice()`, the open water the currents move, and the ice months and extent keep the binary "any ice". `ICE_CLOSING` 1.0 m is Hibler & Walsh's Weddell Sea value; 0.5 m, Hibler's Arctic one, did not converge.
- **`EARTH_GRADIENT` re-anchored, 0.203 -> 0.166.** Less ice weakens the model's own Earth gradient (0.195 -> 0.166), which narrowed the Hadley cells from 29.4 to 27.1 deg and moved the dry belts equatorward (B 44.0 -> 33.5%). The constant is defined as what gives Earth 30 deg, so it follows; 30.0 deg again. Every world's Hadley cells widen by about 11% (the hot and dry 2-deg references: 15.4 -> 17.1 and 25.0 -> 27.6 deg). With the old value the concentration changes nothing on a world without sea ice: both are md5-identical.
- **Measured** (sample Earth at 1 deg, against Beck et al. 2018 by area):

  | run | orbits | by area | A / B / C / D / E | ice NH most / least, M km2 | SH | s |
  |---|---|---|---|---|---|---|
  | before sea ice (`0adc2d5`) | 23 | 57.4% | 59.0 / 48.5 / 52.2 / 43.7 / 96.6 | | | ~19 (another day) |
  | binary cover (`250f122`) | 60, not settled | 59.8% | 63.5 / 44.0 / 56.6 / 61.5 / 87.1 | 23.7 / 9.5 | 41.3 / 20.4 | 56 |
  | `ICE_CLOSING` 1.0, gradient 0.166 | 44 | 57.8% | 59.1 / 47.4 / 57.2 / 49.5 / 89.7 | 20.7 / 4.6 | 30.4 / 7.9 | 41 |
  | real | | | | 15.6 (NSIDC) / ~6.3 | ~19 / ~4.3 | |

  Summer edge 80.5 N (his 80), winter 59.5 N (his 70). Fairbanks 6 / -16 C, Yakutsk 23 / -30, Oymyakon 7 / -26 (real roughly 17/-23, 19/-39, 15/-46, recalled). 60 N's zonal mean -3.1 C (the guide -0.0), 80 N -13.9 (-14.0).
- **What did not work**: an albedo rising with thickness, Eisenman & Wettlaufer 2009's tanh (https://doi.org/10.1073/pnas.0806887106, Eq. 4; their h_alpha recalled, not read), left 0.53-0.79 K at h_alpha 0.25-1 m, since the albedo jump was not the cause. Refactoring the capacity every step instead of monthly made it worse (0.94 K) and cost 10x the refactors.
- **Still wrong**:
  - Southern ice is 1.6x too large in winter and 1.8x in summer. There is no Antarctic Circumpolar Current (*Ocean currents*), and the Southern Ocean has no other heat source.
  - The northern winter ice reaches the North Sea and the Faroes, because there is no North Atlantic Drift beyond the gyres.
  - Interior winters overshoot (Irkutsk -44 C, Norilsk -52), an older land error the frozen Arctic hid.
  - `ICE_ALBEDO` 0.6 serves land snow and sea ice alike.
- The scratch harness and its logs are in `~/Dev/artifexian-transcripts/parked-sea-ice/`.

## Ocean currents (2026-10-16, `ocean.py`)

The diffusion-only model was cold on west coasts (London 2 C, real 11). Two
fixes were tried; what running them on Earth established:

- **Advecting the air's heat with the wind does not help, and is gone.**
  With the full surface wind, mid-latitudes and London overshot (19 C) and
  the poles froze: the overturning cells carry energy poleward *aloft*,
  against their surface flow, so surface-wind advection moves it the wrong
  way. With the zonal wind alone it only smeared continents along their
  latitude, like more zonal diffusion: the score fell to 59-64%, D from 30%
  to as low as 2%. London stayed cold either way because the model's North
  Atlantic itself was ~0 C: the sea had to carry the heat first.
- **Stommel gyres do.** psi from r lap(psi) + beta dpsi/dx = curl(tau)/rho by
  red-black SOR (it diverged at omega 1.9, converges at 1.6; the beta term
  makes the system non-symmetric), psi = 0 on land except islands under
  `ISLAND_CELLS`. The mixed layer is advected along transport / `GYRE_DEPTH`
  (150 m), semi-Lagrangian with a coast-aware interpolation and a global
  energy fixer (`conserved`); Ekman upwelling relaxes coastal cells towards
  the polar sea at `UPWELLING_RATE` 0.1 (at 1.0 Lima froze to 2 C, and the
  fixer handed the cold to the tropics).
- **On Earth**: gyres of 21 Sv, the fastest current 0.79 m/s; every boundary
  current runs the right way (Gulf Stream and Kuroshio NE, Brazil and East
  Australian S, Canary and California S, Humboldt and Benguela N, the North
  Atlantic Drift E), western ones 4-7 times faster than eastern. London
  6/13/0 C, Cfc (was 2/9/-4, ET); Brisbane and Shanghai Cfa; Lima stays a
  desert (BWk). The main-class score is unchanged within noise (63.8%
  against 64.6%): the larger errors (monsoon, Arctic summers) are elsewhere.
- **Cost**: Earth 23 s at 1 deg (25 orbits), ea 13 s. Precomputing the
  bilinear weights per orbit (`interpolator`) and the island labels per run
  took it from 34 s.
- The 5-deg current arrows are drawn with square-root lengths around the
  median speed, or the gyre interiors (a few cm/s) vanish beside the
  boundary currents.

## Generated plates (2026-10-16, `plates.py`)

Phase 1 generated from the planet instead of drawn: `generate(planet, grid,
seed)`, with `planet` the `plates.json` shamash-core writes (radius,
convection degree, plate speed in mm/yr, continental fraction, duration in
Myr, regime). `orogen plates DIR --planet plates.json` repeats a run, byte for
byte.

- **A surface flow field, not a mantle simulation.** Plates only come out of
  3D convection with a yielding lithosphere (Tackley 2000,
  https://doi.org/10.1029/2000GC000036), which takes hours, and one snapshot
  of it is not a history anyway. Hager & O'Connell's flow kernels
  (https://doi.org/10.1029/JB086iB06p04843) are the upgrade if this proves too
  arbitrary.
- **Flow**: v = -grad(phi) + `ROTATIONAL_SHARE` r x grad(psi), the Helmholtz
  split into poloidal and toroidal flow; phi and psi are `noise.on_sphere`
  at `DEGREE_TO_FREQUENCY` x the convection degree. Upwellings sit at phi's
  maxima and the flow runs downhill to its minima.
- **Big plates, in three steps.** (1) The Morse-Smale complex of phi: every
  cell's steepest-descent sink and steepest-ascent source by pointer jumping,
  one piece per connected (source, sink) pair, pieces under
  `MIN_PLATE_SHARE` merged into the neighbour they share most border with.
  (2) A Morse-Smale piece is a convection cell, not a plate, so neighbours
  whose fitted rotations differ least merge until round(
  `PLATES_PER_DEGREE_SQUARED` x degree^2) remain (14 at degree 5). (3) A
  plate over `MAX_PLATE_SHARE` is cut along the basins of a finer field.
  Merging those sub-basins with no mask folded all 43 of one plate's back
  into one; `merged(within=)` keeps the merge inside the plate.
- **Motion**: per plate, the rigid rotation w minimising sum w|v - w x r|^2,
  a 3x3 linear system, plus a ridge term (`SPIN_PENALTY`) on spin about the
  plate's centre, which a small plate's flow barely constrains. The field is
  scaled to an area-weighted mean of `plate_speed`, then capped at
  `FASTEST_TURN` and 160/duration deg/Myr (kept from when one arrow had
  to carry each rotation, which refused over 170 deg). On Earth 13 of 53
  are capped, and the mean lands at 46.2 mm/yr for 49.3 asked.
- **Motion is written as attributes of each plate** (2026-10-20; it was one
  arrow per plate): `plate_motion` turns each fitted w (rad/s, times
  `SECONDS_PER_MYR`) into `direction`, `speed` and `spin` at the plate's
  centre through `motion.attributes`, and `write` puts them on the plate's
  feature in seed/plates.geojson; there is no motion.geojson any more. That
  is exact for every plate: w comes back to 1e-15. An arrow was a rotation
  about start x end, exact only when it started on w's equator, which missed
  the plate for 29 of Earth's 53 (all microplates whose pole lies inside
  them): their rotation was off by a median 72%. shamash-core's CLAUDE.md
  (*Plate motion*) has why direction, speed and spin, and the migration of
  old arrows.
- **Continents** (Gurnis 1988, https://doi.org/10.1038/332695a0: they gather
  over downwellings): finer noise minus `CONTINENT_BIAS` x phi, thresholded
  at the area quantile that gives `continental_fraction`, blobs under
  `MIN_CONTINENT_SHARE` dropped.
- **Polygons** are unions of cell boxes, smoothed by
  `shapely.coverage_simplify`, which keeps shared edges shared, so the plates
  still tile (overlap and gap under 0.1% at 4 deg, tested in shamash-core).
- **On Earth** (degree 5, 1 deg, seed 0; 2.7 s, 0.2 s at 4 deg): 53 plates
  (16 large), the largest 18.8%, 8 over 4%, 16 continents on 29.3%. Seeds
  1-4: 52-61 plates, the largest 19-22%, 7-9 over 4%. The target was Bird
  2003's (52 plates, about 7 over 4%, the Pacific about 20%). Through
  shamash-core's `build.sh` the plates overlap 32.8% at 0 Ma (the
  tutorial's hand drawing: 24.3%), and the DEM has 41.8% land against
  29.3% continent; where the difference comes from is not yet checked.
- **Known rough edges**: coastlines are ragged (5 octaves, no smoothing
  beyond `SMOOTHING_CELLS`), and plate edges keep some of the grid's
  staircase.

### Convection wells (2026-11-19, 0.6.0)

Fabian's request, for shamash-desktop's φ: place upwellings and downwellings by hand. `generate(planet, grid, seed, wells=())` takes `(lon, lat, sign)` (+1 up, −1 down). `with_wells` **blends** the noise potential toward `sign · WELL_STRENGTH` with the weight `exp(−(d/σ)²)`, `d` the great-circle angle, `σ = WELL_WIDTH / degree` (90°/5 = 18° for Earth, one cell of the degree's pattern): `potential·(1−w) + sign·3.5·w`. At the well the potential is exactly ±3.5, beyond what the unit-variance noise reaches (about ±2.8), so an upwelling is a maximum the flow runs away from (a ridge) and a downwelling a minimum it runs into (subduction) wherever they are placed; the plates (`morse_smale` basins) and continents follow. **An additive bump was tried first and is wrong**: on core's seed world an upwelling at (−60°, 20°) landed in a −2.7 trough and +3.5 only lifted it to +0.8, so the high stayed elsewhere. **Without wells the output is byte-identical to 0.5.0** (plates, continents and flow.geojson hashes on a 2° grid, seed 7). Measured 6–18° around an upwelling at (−60°, 20°) and a downwelling at (60°, −30°): outward flow share 1.00 and 0.00, the maximum at (−61°, 19°). No orogen tests: shamash-core's `test_tectonics.Generate` checks it through `map plates`.

## Progress (2026-12-09, shamash 0.4.1, question 5)

Every slow build takes `progress=None`, a callable `(done, total)` or `(done, total, label)`, so a caller can show how far it is; shamash-core logs each call as `(n/N) label`, which shamash-server turns into a `progress` event for the desktop's build bar. Nothing here prints them.

- `climate.build`: after each orbit of the spin-up, `(orbit, MAX_ORBITS)`, on a locked planet `(orbit, LOCKED_MAX_ORBITS)` (200). A climate that settles ends before 60 (Earth at 1°: 23 orbits), so the bar jumps to the end there.
- `erosion.build`: after each erosion step, `(step, steps)`.
- `dem.build`: five stages of the base with labels (crust sampled, plate boundaries classified, coasts measured, uplift found, uplands raised), then the growth steps as before, without a label.
- `hydrology.build`: the six `lap` names of `STAGES`, each with its label (the optional area lap is not counted).
- `deserts.build` four stages, `settlements.build` two, `networks.build` three, all labelled; `texture.build` the rows painted after each chunk of `texture.CHUNK`.

## Köppen per DEM cell (2026-12-08, desktop 0.4.0-rc.5)

Step 5's second part, decided in the session (asked in the chat): TropoPlate's Köppen map follows the terrain, ours was blocks of the climate grid. `climate.build` now classifies every DEM cell (`downscaled_classes`): the 12 sea-level monthly temperatures and the monthly rain are interpolated bilinearly (`sample`) to the cell, the temperature lowered by the lapse rate to the cell's own height, then `koppen.classify`. `koppen.asc` is written on the DEM's grid; the temperature, rain and wind outputs stay on the climate grid. Every reader takes the fine classes (Fabian's answer "everything"): the Köppen lens and legend, Texture, Deserts and Networks (both through `runoff.coarse_index`, which samples a finer grid at the corner of each of its cells). Rain is only interpolated (answer: no sub-grid rain), so rain shadows stay as coarse as the climate grid. The classes come from the DEM climate reads: Terrain's, not the eroded one.

- **The scripts compare on the climate grid**: `koppen.coarsened` takes the area-weighted majority onto it (a coarse cell counts when at least half its area is classified); `score_koppen.py` and `check_rules.py` use it. On ETOPO Earth (0.2° heights, climate at 1°): 56.6% by area in the right main class before, 56.8% after.
- **rc405 at 0.1° → rc406**: shares of land by main class (area-weighted) A 13 → 15%, B 27 → 27%, C 18 → 21%, D 15 → 15%, E 19 → 21%; before, 8% of the 0.1° land lay in climate cells counted as sea and had no class. Mountains get their own D and E bands, ice caps show in Texture. Deserts: 24 → 20 ergs, arid land 7.3 → 6.2 M km². Cities and roads came out identical.
- **Cost**: 2.7 s at 0.1° for the classes; `koppen.asc` is 32 MB at 0.1° (it was under 100 kB at 2°), `koppen.png` 190 kB.
- **Seen, not changed**: on rc405 the land at the south pole has warmer summers (median warmest month 10.8 °C) than the band at 70–80° S (7.7 °C), so the pole is classed D; a later climate question (answer: note it).

## Relief (2026-12-08, desktop 0.4.0-rc.5)

Step 5 of the proposal, the look, decided in the session (asked in the chat): Terrain and Erosion write `relief.png` beside each DEM, a colour image of the heights, which the desktop shows as the height lenses (`dem`, `terrain-dem`) instead of the grey `dem_8bit.png`. Inkscape's height channel and Photoshop stay on the grey DEM.

- **`relief.RAMP`**: a classic hypsometric ramp of 15 stops in metres, sea from a light shelf blue (−1 m) to a deep blue (−11 000 m), land from green (0) through yellow, tan and brown (500–3 000 m) to grey (4 000 m) and white (9 000 m). Chosen from a comparison with TropoPlate's public DEM screenshot and the ramp core's QGIS project had; QGIS now reads the same stops (core writes them into the body's data as `ramp`).
- **Shading**: `texture.hillshade` (its exaggeration and 45° sun) at azimuth 315°, on land 0.55 + 0.45 × shade, at sea 0.9 + 0.1 × shade. Lakes and rivers are not drawn in; they stay Hydrology's layers over it.
- The image is opaque RGBA at the DEM's resolution: about 8 MB at 0.1°.

## Many small continents (2026-12-11, shamash 0.4.4-rc.4)

Earth's history from Müller et al. 2019 (questions 114–122 in Obsidian "2026-12-10 shamash 0.4.4"; converter and measurements in `~/Dev/shamashtest/muller2019/research`) draws Müller's coastlines as continents: about 260 pieces and 26 000 vertices a snapshot, simplified to 0.05°, where generated and drawn worlds have tens. Two things broke:

- **`ridges.next_state` was quadratic in the pieces of land**: for each piece it rebuilt every continent's union to find the one it overlaps most (9008 `unary_union` calls, 268 of 278 s on the 245 Ma snapshot with the unsimplified coastlines). Each union is built once now (`joined`): 10.7 s.
- **`split_continents` found land on no plate that was not**: `drawn_shape` can return a GeometryCollection with stray lines, and GEOS's difference of the land with the plates' union then returned a 49 deg² piece lying wholly inside the plates (Müller at 100 Ma), which was kept fixed beside the same land moving on its plates. Both sides are taken through `ridges.polygonal` and the difference is snapped to `rotation.JOIN_GRID` (a snapped overlay refuses mixed-dimension input).
- **Byte-identical elsewhere**: the 49 files `reconstructed/`, `next/` and `crust/` of three snapshots (rc443p ocean, rc443 jungle, rc442-flat) hash the same as with the committed code; core's `test_tectonics` passes. The 50 Müller snapshots build in 7 min 43 s (Tectonics 4.1–14.5 s each) without a warning.

## Imported textures (2026-12-10, shamash 0.4.3-rc.6)

Questions 72–77 in Obsidian "2026-12-10 shamash 0.4.3". **Pillow is a dependency since then** (72a; Fabian's approval): orogen's own PNG reader takes only the unfiltered PNGs orogen writes, and a numpy decoder of PNG's Paeth filter took about 110 s for 10000 × 5000. `texture.image_report(path)` (format, mode, size; Pillow's unreadable and decompression-bomb errors become a `ValueError` naming the file), `image_problem(found)` (not 2:1, or wider than `LARGEST_IMPORT` 21600 × 10800; `Image.MAX_IMAGE_PIXELS` is set to that), `imported(path, width, out)` (RGBA, Lanczos to `width × width/2`, written with `write_rgba` so `read_rgba` and the Photoshop export read it, `texture.json` with `imported`, `source` and `width`) and `imported_from(out)` (the file name, or None for a painted texture).

## The reverse run (2026-12-10, shamash 0.4.3-rc.5)

Questions 65–69 in Obsidian "2026-12-10 shamash 0.4.3". `tectonics.json` may carry `"drawn"`: `reconstruction.DRAWN_AT_END` (1) makes the drawing the snapshot's present instead of its start. `build` then sets `drawn_at = 0.0` (else `duration`), and `snapshot(features, poles, duration, t, drawn_at)` turns each plate by `angle · (drawn_at − t) / duration`, so the frames run from the drawing turned back (at `duration` Ma) to the drawing itself (at 0 Ma); `stage` labels the reports "as drawn (t Ma)" or "at t Ma". The start is left unresolved in the frames (65a; resolving it put the end 31–42 % of the surface off the drawing, its land 8–21 %): the plates overlap where seafloor is born later and leave gaps where it is consumed later, about 31–42 % each after 200 Myr. Only the crust is resolved: `crust.simulate(..., held=)` with the start's continents per plate, and `crust.resolved` puts continental samples on their own continent's plate and samples on no plate on the nearest one. The 0 Ma frame and `next/` match the drawing to about 1e-6 of the surface (plates and land, measured on rc434 and rc434-generated turned back). Forward builds are byte-identical (md5 of the 98 files `reconstructed/`, `next/` and `crust/` of two phases). The crust keeps losing continental area as it does forward (rc434: 14.3 % drawn land, 5.3 % continental crust at 0 Ma).

## Fitted plates (2026-12-10, shamash 0.4.3-rc.4, `fitting.py`)

Plates fitted to drawn continents, decided as questions 51–63 in Obsidian "2026-12-10 shamash 0.4.3"; the research and experiment are in "2026-12-10 shamash fitted plates research". `fit(planet, grid, seed, polygons)` takes the drawn land as coordinate rings (core imports no shapely) and returns what `plates.generate` does, plus `breakup`, so `plates.write` and `plates.summary` take it unchanged.

- **Land** is every cell a drawn polygon touches (`pieces_of`, an STRtree query of the cell boxes), so small islands keep a cell. Polygons sharing cells are one continent (`joined`, union-find). A continent is cut across a neck under `NECK_KM` 300: its cells farther than 150 km from the sea are its inland cores, and each cell goes to the nearest core (`Grid.nearest(..., among=)`).
- **Breakup** when one continent holds `SUPERCONTINENT_SHARE` 0.8 of the land: an upwelling at its centroid as wide as the 70th percentile of its reach (`upwelling`), and the supercontinent cut along the basins into fragments of at least `FRAGMENT_SHARE` 0.1 of it (`fragments`).
- **Downwellings** (`downwellings`, after Gurnis 1988): at the ocean cells farthest from land, at least `WELL_SPACING` 36° apart and `OPEN_OCEAN` 15° from land, each as wide as its distance to land. Hand-placed wells are not used (question 60a).
- **Boundaries** follow generate's potential (the noise plus the wells at `WELL_WIDTH`/degree, `morse_smale`); the **motion** follows the wide wells (`velocity`). The wide wells alone gave one basin over a compact supercontinent.
- Each continent with its margin (`with_margins`: `dem.PASSIVE_SHELF_WIDTH` 88 km, at least `MARGIN_CELLS` 1.5 cells) is a locked core: `merged`, `rigid`, then `split(..., whole=cores)` (`kept_with_land` merges ocean pieces only among themselves), `kept_whole`, and `with_microplates(..., land)` keeps microplates off land.
- **Turn cap**: `LARGEST_TURN` 90° over the snapshot, `BREAKUP_TURN` 45° on a breakup (at 90° the fragments close again within 200 Myr). `plates.moving(..., turn)` is the shared tail of `generate` (160°) and `fit`. Most fitted plates are capped: mean speed 34.5 mm/yr on fitted Earth, 21 on a breakup, against 49.3 asked; `summary` gives `mean_speed` (area-weighted) for the log.
- `generate` stays byte-identical (md5 of its written outputs at 1, 2, 4° × 4 seeds × with and without wells). 3–9 s per fit at 1°. One continent over a quarter of the sphere keeps a plate of 36–42 % (63a); a breakup for it is an option for the Wilson cycle round, as are the caps.

## Imported drawings (2026-12-10, shamash 0.4.3-rc.3)

shamash-core's Map Import uses three functions here, since core does not import shapely: `reconstruction.repaired(geometry)` gives (the repaired MultiPolygon as GeoJSON, `shapely.is_valid_reason` or None, the change in lon/lat area as a share), `make_valid` then `tiling.cleaned` at `rotation.JOIN_GRID` and `tiling.parts`; `reconstruction.drawn_report(plates, polar_limit)` is the drawing as Tectonics will read it (`drawn_shape`, `tiling.without_slivers`, `tiling.tiling`, `tiling.drawing_problems`) as a dict; `tiling.land_share(geometries)` the union's `surface_fraction`. A bow tie becomes two parts with "Self-intersection[5 5]" and change 0.


## Needles in the next snapshot (2026-12-09, after shamash 0.4.1)

Tectonics of a second snapshot failed with `GEOSException: TopologyException: unable to assign free hole to a shell` (seen on the 0.4.1 scratch project, `earth` at 5° tectonics). Traced on copies of it:

- **The failure**: one continent piece of plate 107 at 10 Ma. `rotation.pieces` had cut a sliver along a 30° cell edge whose outline ran 13° out and back along the same vertices; turned, `_ring`'s `buffer(0)` made of it an invalid MultiPolygon of negative area with a hole, and the snapped `union_all` refused it.
- **Where the needle came from**: the plate itself, as `temp/seed/plates.geojson`, a copy of the earlier snapshot's `next/plates.geojson`. The drawing and every reconstructed frame of the earlier snapshot were clean (one stray tip in one frame); `ridges.ridged` made 73 needles (outlines turning back on themselves, consecutive edges antiparallel) in 27 features. 79 of the tips came from `union` of a plate with its Voronoi share: the two meet along one line whose vertices differ in the last bits; the gaps (8) and shares (11) had a few of their own. Some were cracks into a plate rather than needles out of it.
- **The fix, both ends**:
  - `ridged` unions polygons only (`polygonal`: a share or a disjoint plate can hold stray lines, which a snapped union refuses as mixed-dimension) at `rotation.JOIN_GRID`, and cleans each grown plate with `tiling.cleaned`.
  - `reconstruction.build` reads every drawn plate and continent through `drawn_shape` (`buffer(0)`, `tiling.cleaned`, `rotation.folded`), so a seed written before the fix, or a needle drawn in QGIS, reconstructs.
  - `tiling.cleaned`: a closing and an opening by `NEEDLE` 1e-6° (about 0.1 m on Earth; buffers of +1, −2, +1 × `NEEDLE`, mitred), then snapped to the grid. Snapping alone was tried first: it removed the 1e-15° needles but left one 5.7e-10° wide whose two sides round to different grid points; the opening alone left a crack.
- **Checked**: the scratch project's second snapshot reconstructs from its old seed; a chain through core's own steps (first snapshot rebuilt, `map next-snapshot`, Tectonics) has no needle in any `gplates/` or `next/`, and the next drawing tiles the globe (overlap 3.6e-8, gap 8.3e-8 of the sphere, against 7e-9 and 6e-8 before). On rc417 (generated plates, one snapshot) Tectonics changes no crust grid; the frames differ by at most 1e-8 of the sphere per plate until plate 107 crosses the North Pole (below). Core's `test_tectonics` checks both ends (`test_the_next_present_has_no_needles_or_cracks`, `test_needles_and_cracks_are_cleaned_from_a_drawing`), each mutation-probed: 8 needles without the ridges fix, 1 with snapping only.
- **Then: a plate crossing a pole grew** (Fabian: fix it next). rc417's plate 107 is drawn at 0.082863 of the sphere and kept it to 30 Ma; after crossing the North Pole (by 20 Ma) it was 0.083408 at 0 Ma, +0.66%. One of its pieces, cut from a notched plate edge, turned into a ring that reached 8.5° of longitude past its own first vertex. `_ring` closed it along that vertex's meridian, so the closing edge cut the ring: the outline enclosed a second, inner loop of opposite winding (0.000315 of the sphere), and `buffer(0)` kept the outer face whole instead of subtracting the loop, +2.2% on the piece. **Fix**: the closure starts at the ring's vertex nearest the pole it closes through. Nothing on the ring lies poleward of it on that meridian, so the cut cannot cross the ring, and the closed outline is one fundamental domain of the ring around the pole. With it, over all 21 frames of rc417 no plate differs from its drawn area by more than 0.10% (before 0.66%, and 2.9% with the needle fix alone, whose pieces started elsewhere); plate 107 ends at 0.082868; the crust grids are unchanged. What remains is the straight lon/lat edge between turned vertices (`WIDEST_STEP`). Core's `test_a_ring_reaching_past_its_own_start_round_a_pole_keeps_its_area` is that piece simplified to 9 vertices, turned as at 20 Ma; it fails without the fix (+1.0%).

## Inland basins (2026-12-09, shamash 0.4.2)

Round 0.4.2's third topic (questions 18–21 in Obsidian "2026-12-09 shamash 0.4.2"): the world's endorheic share was 0.077 against Earth's often-quoted ~18% (our hydrology gives Earth's real relief 10.0%, see *Checked against Artifexian's rules*). Measured with `~/Dev/projects/harnesses/shamash/drainage` (eroded DEMs; land within 60° S – 90° N; Köppen B as arid, Beck et al. 2018 for Earth; closed = Priority-Flood fill deeper than 10 m; endorheic land per cell as `hydrology.endorheic_share` finds it).

- **What was missing**: at 0.1° Earth has 7.9% of its land in closed depressions (arid land 9.7%), rc419 0.7% (arid 0.8%), and our endorheic land was not concentrated in the arid land (5.3% against 5.0%). Earth's largest arid ones are wide and shallow (Chad 487 000 km², Tarim, the Sahara's, the Aral, Iran's, the Okavango and Makgadikgadi, Junggar, Sistan, Balkhash: 100 000–500 000 km², 20–350 m deep, floors 0–900 m). Its humid ones at this resolution are mostly basins behind gorges narrower than a cell (Congo, Pannonian, Sichuan, Amur, the Colorado Plateau), so the target is arid land only (question 20). Our base rises steadily from the coast inland and the uplands only lifted (clipped at 0). Arid land is also 24% of ours against 34% of Earth's, a climate question left open.
- **Sags over downwellings** (`dem.uplands`, question 19): the dynamic topography goes negative too, `SAG_DEPTH` 500 m × a ramp from `SAG_FROM` −0.2 to `SAG_FULL` −1.2 of the same field the uplands rise from (half convection potential, half noise), after Crosby, Fishwick & White 2010 (abstract read: 400–600 m of recent convective drawdown under the Congo basin; DOI checked through Crossref). A sag never takes the base of land below `COAST_HEIGHT` (`compose`). The floor the growth may not cut below sinks with it (`UPLAND_FLOOR` of it).
- **Measured at 0.25°** (copies of tibet-7's crust through Terrain, Climate, Erosion and Hydrology; Earth / no sags / sags): closed arid land 9.7 / 0.6 / 1.9%, all land 7.7 / 0.5 / 1.1%; endorheic arid land – / 5.7 / 10.4%, other land – / 4.1 / 5.4%; Hydrology's endorheic share – / 0.072 / 0.091, terminal lakes 25 → 36, salt flats 5 → 14; land 27.9 → 27.8%. Sags deeper than 100 m cover 31% of the land, but only 5.5% of them are closed after Terrain and 2.7% after Erosion (arid sags 8.8 and 5.6%; measured before the clamp below): a sag about 1000 km wide often reaches the coast, and the rivers cut the rims of the others.
- **The clamp must include the noise**: holding only the coast rise plus the sag at `COAST_HEIGHT` let the base's noise (`ROUGHNESS` 150 m) take sagged interiors below sea level; core's `test_drawn_continents_are_the_land_instead_of_the_reconstructed_ones` caught it (72.6% of a drawn continent land, against more than 80%). The sag now stops where the whole base, noise included, would fall below `COAST_HEIGHT`.
- **Erosion opened the basins Terrain left** (question 22): after Terrain 5.9% of the arid land lies in closed basins deeper than 10 m (13.5% of the arid sags), after Erosion 1.9%. Of the basins Erosion opened, the spill level fell by a median 26 m and the floor rose by 1 m: rivers cut the outlets. Erosion's dryness came from `rain.wetness`, the climb from the sea, which is 0 on nearly all low desert (median 0.00 in the closed arid basins), so their lakes filled to the spill level too. Now:
  - `erosion.desert_dryness`: Climate's Köppen classes per DEM cell, `DESERT_DRYNESS` 1 for BWh and BWk, 0.5 for BSh and BSk; Erosion's dryness is the larger of it and the orographic one; without `koppen.json` (a climate built before, or a test) it is 0. The aridity index P / Thornthwaite PET was tried first and dropped: the climate gives cold land very little rain (median 37 mm a year in D, 24 in E), so it called 63% of the D land dry.
  - `erosion.spilled`: the cell where water leaves a depression at least `lakes.MIN_LAKE_DEPTH` deep passes on (1 − the depression's mean dryness) of what reaches it, so a dry basin's outlet is cut by less water, a fully dry one by none (as Hydrology's terminal lakes keep theirs).
  - Tried and dropped: the same outflow rule in the growth: Terrain's DEM changed, its closed arid share did not (5.9%).
  - At 0.25° on the sags run (sags / + Köppen dryness / + less outflow; Earth): closed arid land 1.9 / 2.6 / 3.3% (9.7), all land 1.1 / 1.3 / 1.5% (7.7); arid land draining inland 10.4 / 17.5 / 19.1%, other land 5.4 / 5.7 / 5.8%; Hydrology's endorheic share 0.091 / 0.110 / 0.114, terminal lakes 36 / 44 / 48; lake overflow 181 000 / 231 000 / 233 000 km³ of 5.5 M eroded.
- **Measured at 0.1°** (`~/Dev/shamashtest/rc420`, rc419 with Terrain, Climate, Erosion and Hydrology again; board `~/Nextcloud/projekte/350 shamash/research/2026-12-09-0.4.2-basins-earth-rc419-rc420.png`; Earth / rc419 / rc420): closed arid land 9.7 / 0.7 / 5.3%, all land 7.9 / 0.6 / 2.4%; arid land draining inland – / 5.4 / 20.6%, other land – / 4.9 / 8.6%; Hydrology's endorheic share – / 0.077 / 0.138, lakes 313 → 535, terminal lakes 95 → 166, salt flats 43 → 47. The plateau: interior rise 219 / 231 / 156 m, spread 632 / 371 / 329 m, closed deeper than 10 m 15.8 / 4.2 / 7.6%. Terrain 509 s, Erosion 147 s. Finer cells keep more than 0.25° did (closed arid 3.3%).
- **A third of the inland drainage is polar**: 31% of rc420's endorheic land lies poleward of 60° N, where 34% of the land drains inland (rc419: 40% and 25%); Earth's Arctic drains to the sea. The climate gives cold land very little rain (median 24 mm a year in E, 37 in D), so Hydrology's lakes there are terminal. A climate question, like the arid share.
- **Still open**: closed arid land is about half of Earth's; arid land is 24.7% of ours against 34% of Earth's, and the far north too dry (the climate).

## Plateau interiors (2026-12-09, shamash 0.4.2)

Round 0.4.2's second follow-up (questions 5–13 in Obsidian "2026-12-09 shamash 0.4.2"): M7's plateau was a dome without inward drainage. Measured with `~/Dev/projects/harnesses/shamash/plateau` (the largest area above 2 km within 60°, its median height by distance inward from its edge, the spread of heights beyond 150 km inward, and the share of its cells in Priority-Flood basins deeper than 10 and 50 m; Earth from the ranges harness's GMT reference), first on copies of tibet-7 at 0.25°, Terrain traced through `growth.grown`.

- **What made the dome**: the largest plateau (2.2 M km², plates 116 and 119) has no uplift at all: an old collision, standing on crust 64–67 km thick (Terrain lifts the crust of 20 Myr before the present). From 150 to 400 km inward it rose 870 m (Earth's Tibet 290 at 0.25°, 219 at 0.1°): about a third the root thickening inward, a third `dem`'s coast rise (450 m, e-folding 400 km inland), a third the edges eroding harder. The flanks already matched Earth's (2.5 / 3.5 / 4.1 km in the outer 150 km). So the edge ranges first chosen (the uplift a plateau holds back placed at its rim) would have changed nothing: nothing is held back there.
- **Lower crust flows** (`crust.flowed`, Tectonics, every 2 Myr step after the thinning): continental crust thicker than `FLOW_FROM` 50 km is mobile, fully from `FLOW_FULL` 60 km; thickness diffuses between lattice neighbours on the same plate, each pair weighted by its less mobile sample, so the interior evens out and the edges stay steep; explicit substeps, volume conserved (lattice cells have equal area). K = h³ ρ g (1 − ρ/ρm) / (12 μ) for a channel `CHANNEL_THICKNESS` 15 km thick of `CHANNEL_VISCOSITY` 1e18 Pa s: 36 900 km²/Myr. After Clark & Royden 2000 (DOI checked through Crossref; the text was not read: the formula and their ~1e18 Pa s for eastern Tibet's gentle margin are recalled). At 1e19 Pa s it barely acted (the root's lift rose +490 m inward, was +517), at 1e18 it is flat (+21 m). Tectonics' time is unchanged (34 s at 1°).
- **No coast rise on thick crust** (`dem.compose`): the rise above `COAST_HEIGHT` fades with `thickened(then)`, 0 at 50 km and 1 at 60 km of crust, so a plateau stands on its root alone.
- **Interior ranges** (`dem.interior_ranges`, heuristic, no source): an uplift rate of `INTERIOR_RANGE_RATE` 1.2e-4 m/yr × `thickened` × ridged noise (3 octaves, `INTERIOR_RANGE_FREQUENCY` 40, seed + 12000), standardised, so half of it rises and half sinks: low ranges with basins between, wherever the crust is thick, active boundary or not. Earth's Tibetan basins form between ranges that keep rising; a plateau that does not deform has its few pits drained by the rivers (0.1% of its cells in basins, at any dryness). The levelling passes it as relief (0.6 of it on a plateau at its height), so ±1.1 km of uplift (p10/p90) becomes about ±0.4 km.
- **No dry smoothing on thick crust** (`growth.grown(thick=)`): M7's diffusion flattened the ranges away, the interior's spread stayed about 380 m at any rate; without it 1.2e-4 m/yr gives 652 m (Earth 627 at 0.25°). Elsewhere dry ground is smoothed as before.
- **Basins keep part of their depth** (`growth.BASIN_KEPT` 150 m): a closed basin fills towards `BASIN_KEPT` × dryness below its spill level, no longer to it (a basin filled to its spill level drains). With the ranges, 4.0% of the plateau in basins deeper than 10 m against 1.2% with the old fill (deeper than 50 m 2.7 against 0.2%); without ranges it changed nothing.
- **Tried and dropped**: dryness from wetness 0.6 instead of `DRY_FROM` 0.4 (closed 3.4 → 4.0%, not kept). Ranges parallel to the plateau's edge (questions 14 and 16: bands every 150 km of distance inward from the 50 km crust contour, wandering and segmented like `orogeny.folds`): on a roundish plateau they are concentric rings, and measured worse (interior rise 446 m against 267, closed 2.8% against 4.0%, the area above 2 km 1.62 against 1.87 M km²); Tibet's grain follows its long axis.
- **Erosion keeps dry basins too** (question 15): a lake takes sediment only up to `rain.BASIN_KEPT` × dryness below its spill level (dryness from `rain.wetness` of the heights Erosion starts from); what it cannot take counts as overflow. On rc419: closed deeper than 10 m 4.2 → 5.9% of the plateau, deeper than 50 m 2.7 → 4.0% (Terrain's DEM 8.8 / 7.2%); lake overflow 268 000 → 333 000 km³ of 6.0 M eroded. `BASIN_KEPT` moved from `growth` to `rain`, since `growth` imports from `erosion`.
- **Measured at 0.1°** (`~/Dev/shamashtest/rc419`, rc418 with Tectonics, Terrain, Climate, Erosion and Hydrology again; board `~/Nextcloud/projekte/350 shamash/research/2026-12-09-0.4.2-plateau-earth-rc418-rc419.png`), eroded DEMs, Earth / rc418 / rc419: the plateau's interior rise 219 / 789 / 231 m, spread 632 / 555 / 371 m (476 in Terrain's DEM), closed deeper than 10 m 15.8 / 0.0 / 4.2% (8.8% in Terrain's: Erosion's sediment and lakes fill half), deeper than 50 m 11.4 / 0.0 / 2.7%. Land: relief above 3 km 224 / 335 / 373 m, smooth there 29 / 18 / 12%, above 3 km 3.5 / 5.8 / 5.9%. Hydrology: endorheic share 0.079 → 0.077, lakes 200 → 313, terminal lakes 81 → 95, salt flats 39 → 43. Terrain 511 s.
- **Still open**: the ranges are round and worm-like where Tibet's run long and east–west; Erosion fills half the basins; high ground is rougher than M7 made it. The world's inland drainage cannot come from the plateau (1.5% of the land): Earth's ~18% is mostly dry lowland interiors.

## Dry plateaus (2026-12-09, shamash 0.4.1, M7)

Question 28 of rc.6, deferred to 0.4.1: Tibet is flat because it is dry and drains inward, while the growth eroded everywhere under uniform rain. Prototyped on `~/Dev/shamashtest/tibet-*` (rc417, Terrain at 0.25°), measured with the ranges harness against Earth; then `~/Dev/shamashtest/rc418`, rc417 with Terrain, Climate, Erosion and Hydrology again at 0.1°.

- **Rain in the growth** (`rain.py`, `growth.grown`): every `RAIN_EVERY` 5 Myr, the climb moist air needs on its easiest way in from the sea (Dijkstra from every sea cell, each step costing its rise, descents free), on a grid of about `RESOLUTION` 1° that takes each block's highest ground, smoothed back onto the DEM grid. Wetness = `DRIEST` 0.05 + 0.95 exp(−climb / `SHADOW_SCALE` 3000 m) weights the drainage area of the stream-power law. After Roe 2005. Median wetness on rc417's land: 0.86 below 500 m, 0.16 above 3 km (at a 2000 m scale).
- **Dry ground levels** (`rain.dryness`: 0 at wetness `DRY_FROM` 0.4, 1 at `DRIEST`): closed basins fill that share of their depth to the spill level every step (`growth.eroded(dryness=)`), and land diffuses by `DRY_SMOOTHING` 0.5 × dryness of a 5-point Laplacian step (`growth.smoothed`). Fielding et al. 1994 for the flatness of Tibet's internally drained interior (title and DOI checked through Crossref; the text was not read, the finding is recalled).
- **Tried and dropped**:
  - The climb *beyond* the cell's own height (the rim it hides behind): air nearly always reaches a cell up a valley, so it was about 0 everywhere (median 0 m, p90 under 160 m) and changed nothing.
  - Filling every closed basin by 1 − wetness: the wet lowlands' basins filled by up to 470 m (the lakes kept since rc.4 gone); hence `DRY_FROM`.
  - Two 3 × 3 box passes for the smoothing: their response has a zero at a 3-cell wavelength, and the short spectral slope at 0.25° (1–5 cells) fell to 0.88.
  - Rivers dying out in dry ground (water accumulated net of an evaporation share, clamped at 0) with basins kept 50 m below their spill level and no fold relief on dry plateaus: at a share of 0.3 every dry high area stopped eroding (land above 3 km 9.9%, above 5 km 3.2%, Earth 3.4 and 0.5); at 0.15 it changed little. Neither made inward drainage: land above 3 km in closed basins deeper than 10 m went 0.5% (rc417's world at 0.25°) to 3.9% at best. The levelling builds a dome, and nothing raises the rims above the interior; that would be the uplift's job (Tectonics), not erosion's.
- **Measured at 0.1°** (rc417 → rc418, eroded DEMs, 60° S – 60° N; Earth in brackets): land at 0–0.2 / 0.2–0.5 / 0.5–1 / 1–2 / 2–3 / 3–5 / above 5 km 30.0 / 32.8 / 17.8 / 14.0 / 2.6 / 2.6 / 0.1 → 29.2 / 32.0 / 16.9 / 13.0 / 3.0 / 5.1 / 0.7% (27.5 / 30.5 / 20.4 / 15.3 / 2.9 / 2.9 / 0.6); largest area above 2 km 0.84 → 2.20 M km² (3.89); relief above 3 km 406 → 335 m (224), smooth there 6 → 18% (29); at 1.5–3 km 176 → 208 m (212). Hydrology: endorheic share 0.082 → 0.079, terminal lakes 82 → 81, salt flats 33 → 39. Terrain 516 s (rc417's about 490). Board: `~/Nextcloud/projekte/350 shamash/research/2026-12-09-0.4.1-tibet-rc417-rc418.png`.
- **What it does and does not**: one broad, smooth plateau with steep flanks where the dry interior was a crest with radial valleys, and the other high areas smoother; too much ground stands above 3 km (5.8% of land against Earth's 3.5%), because dry ground erodes less. It does not drain inward.

## Mountain ranges refined (2026-12-09, desktop 0.4.0-rc.6)

Fabian's request: compare our ranges with TropoPlate's and Earth's and refine them. Decided as questions 22–26 under rc.6 in Obsidian "2026-12-05 shamash 0.4 plan". The comparison used GMT's 5-arcminute `earth_relief` averaged to 0.1° (`~/Dev/shamashtest/reference/earth_0.1.bil`, Int16, heights × 2; the ETOPO download kept breaking off), land between 60° S and 60° N, area-weighted. The scratch scripts are not kept.

- **What differed** (rc410): no plateaus, so the high ground was all slope (local relief above 1.5 km 1.7× Earth's) and the 1–2 km band two-thirds of Earth's; every range one crest with herringbone valleys; high ground in round blobs (187 areas above 2 km against Earth's 616).
- **Narrower, asymmetric uplift** (`orogeny.UPLIFTS`: m/yr, peak, front, back km): collision 2.0e-3, 40, 80, 160 (was 1.5e-3, 500 km to each side), subduction 1.3e-3, 200, 120, 250, arc 2.5e-4, 150, 100, 100. `falloff` takes the front width before the peak and the back width behind it; collisions reach across the boundary, the other kinds only the overriding side. After Cordonnier et al. 2018 (ranges steep over the main fault).
- **Folds and segments** (`orogeny.folds`, `segments`): each kind's uplift × (1 + 0.6 cos(2π (x + wander)/λ)), λ 60 km but at least 4 cells (so 111 km at 0.25°), the wander noise half a wavelength; the whole × exp(0.5 noise) along the boundaries. Cordonnier et al. 2018 sum folds of 3–15 km into the uplift; those are sub-grid here.
- **Plateaus** (`growth.levelled`, every step): the regional uplift (smoothed over 50 km) fades where the ground smoothed over 50 km nears `PLATEAU_HEIGHT` 5000 m × Earth's gravity over the body's (a 1000 m ramp), and what is held back is spread over 150 km onto ground below it; the folds and segments (uplift minus its regional mean) stay, so ridges rise on the plateau. After Braun & Yamato 2010 (a wedge with basal creep widens into a flat plateau). Holding back all of it made smooth grey slabs (rc411).
- **Rock strength** (`growth.strength`): the stream-power k × exp(0.7 noise).
- **Uplands** (`dem.uplands`): dynamic topography, up to `UPLAND_HEIGHT` 2200 m × lighter on land, from half the convection potential (`<body>/tectonics/convection/convection.asc`, standardised; generated plates only) and half noise, where positive; it is added to the base and half of it to the floor erosion may not cut below. As an uplift rate it eroded away (the 1–2 km band 9.0 → 8.5% at 0.25°). After Glišović & Forte 2019.
- **Crust thins faster** (`crust.THINNING` 25 Myr, was 50; question 26). The round blobs were the crust: collisions stack subducted crust onto the overriding plate wherever the plates overlapped, and over 200 Myr wide areas ended 57–69 km thick (5.8% of continental crust above 50 km, Earth's about 2%), which Airy lifts as round 3–4 km domes with radial valleys. Changes Tectonics, so a snapshot needs Tectonics again.
- **Seen and set aside**: two more noise octaves on the plain (down to ~50 km at 0.1°) moved nothing: lowland relief was already Earth's (27 against 23 m); the short-scale spectral slope is dominated by mountain flanks.
- **Measured** (`~/Dev/shamashtest/rc414`, rc410's world with Tectonics again, Terrain at 0.1°): land at 0–0.2 / 0.2–0.5 / 0.5–1 / 1–2 / 2–3 / 3–5 / above 5 km 27.6 / 31.7 / 21.0 / 14.5 / 2.4 / 2.4 / 0.4% (Earth 27.5 / 30.5 / 20.4 / 15.3 / 2.9 / 2.9 / 0.6, rc410 29.5 / 35.1 / 19.0 / 9.1 / 3.7 / 3.3 / 0.4); the largest area above 2 km 0.84 M km² (rc410 2.62, Earth 3.87); local relief at 1.5–3 km / above 3 km 368 / 530 m (rc410 351 / 408, Earth 212 / 224): narrow, fast ranges are steep. Terrain 490 s at 0.1° (360 before). Board: `~/Nextcloud/projekte/350 shamash/research/2026-12-09-rc6-ranges-earth-rc410-rc414.png`.
- **The three left open, tackled in order** (Fabian, the same day; `~/Dev/shamashtest/rc415`, rc413's crust, Terrain at 0.1°; board `2026-12-09-rc6-ranges-earth-rc414-rc415.png`):
  - *Stripes on plateaus*: the fold amplitude varies in patches from 0 to `FOLD_AMPLITUDE` 0.8 (`FOLD_PATCH_FREQUENCY` 16), `FOLD_WANDER` 1 wavelength over 4 octaves (was 0.5 over 3), and a plateau keeps `PLATEAU_RELIEF` 0.6 of the fold relief (was 1). The stripes are gone.
  - *High ground rougher than Earth's*: on Earth a quarter of the ground above 2 km has a local relief under 150 m (plateaus), on rc414 4%. The plateau height now varies by region (`plateau_levels`: 0.6–1 × `PLATEAU_HEIGHT`, noise of frequency 6), so some plateaus level near 3 km, Altiplano-like. Relief above 3 km 530 → 405 m (Earth 224); at 1.5–3 km it stays 372 m (Earth 212), the flanks of the narrow ranges. Tried and dropped: hillslope diffusion in the growth (30–400 m²/yr smeared the ranges into soft blobs), a 300 km plateau spread (no change).
  - *Fewer high areas*: at 0.25° the counts nearly agree (258 areas above 2 km against Earth's 294); the gap at 0.1° (209 against 616) is Earth's small isolated peaks, mostly volcanoes, which nothing here makes. What does differ: Earth's largest area above 2 km is 4.6× ours (Tibet) and more elongated (8.1 against 2.3). Not changed.
  - Land bands at rc415: 27.6 / 31.6 / 21.0 / 14.5 / 2.5 / 2.6 / 0.2% (above 5 km 0.4 → 0.2, Earth 0.6). Terrain 493 s.

- **Fourth round** (Fabian: "Let us do it in the proposed order"; questions 27–28):
  - *Roughness at 1.5–3 km*: on Earth 25% of that band is smooth (local relief under 150 m: Ethiopia, Iran, Mongolia, the Colorado Plateau), on ours 13%. Uplands now reach `UPLAND_HEIGHT` 3000 m with `UPLAND_SHIFT` −0.2 (was 2200, 0), so about the same area stands higher.
  - *Volcanoes* (`volcanoes.py`, no CLI verb): arc volcanoes on `ARC_SHARE` 0.3 of the subduction and arc samples (every 0.5°), at the volcanic front (`FRONTS`: 180 km behind a subduction, 150 behind an arc; England, Engdahl & Thatcher 2004: above the slab at about 100 km depth), up to `ARC_HEIGHT` 1500 m; `HOTSPOTS` 40 over the convection potential's top `HOTSPOT_SHARE` 10%, `HOTSPOT_SPACING` 500 km apart (Morgan 1971's plumes), up to `HOTSPOT_HEIGHT` 2500 m on land and `SEAMOUNT_HEIGHT` 6000 m from the sea floor, so some emerge as islands; each a cone (1 − d/r)^1.5 of radius `RADIUS` 20 km but at least `RADIUS_CELLS` 1.5 cells, sizes from `SMALLEST` 0.5 to 1, seeded from `seed + 10000`. They are added after the growth and the depressions; arcs follow the coast warp (`moved`), hotspots do not.
  - *Volcanoes are young* (question 27, a): Erosion cut the small peaks by a median 564 m in its 2 Myr, so Terrain writes the cones as `volcanoes.png` (16-bit, 0 to dem.json's `volcanoes` m) and `erosion.build(young=)` erodes the DEM without them and adds them back; `dem.volcano_heights(dem_path)` reads them (None for an older DEM), core's Erosion and the CLI's `erosion` pass them. With an area, the cones outside are kept from the earlier file like the heights.
  - *What the high-area count meant*: measured before Erosion, rc415 had 777 areas above 2 km (Earth 616); Erosion took most small ones below 2 km. By size (Earth / rc416 before Erosion / after): 1–4 cells 268 / 240 / 45, 5–49 cells 183 / 116 / 79, 50+ cells 48 / 90 / 86. So the earlier "fewer high areas" was Erosion's; ours also has more separate large areas than Earth, whose join into a few huge ones.
  - *Tibet* (question 28, a: deferred to 0.4.1): collisions widened by 8 or 4 km per mm/yr of closing made broad, rugged belts, not a plateau, and roughened the 1.5–3 km band again (263 → 378 / 315 m at 0.25°). Tibet is flat because it drains inward and is dry; the growth erodes everywhere with uniform rain.
  - **Comparisons must use the same DEM**: compare.py's `rcNNN` reads the eroded DEM; a Terrain-only prototype must be compared with a world's `terrain/` DEM.

## Boundaries warped with the coast (2026-12-09, desktop 0.4.0-rc.5)

The Remap of the proposal's step 4, decided as questions 17–21 under rc.5 in Obsidian "2026-12-05 shamash 0.4 plan" (all a). An experiment first: `~/Dev/shamashtest/rc409`, rc408 with only Tectonics at 0.5° instead of 1°, made the sea floor finer but hardly changed the land (median 107 m, Tectonics 61 → 143 s); what showed on land were the plate outlines, generated on the 1° grid. So instead of simulating again (17a), the fields the plates give the DEM are displaced like the coast:

- `dem.displaced` is the coast's displacement (the two noise fields of *Coast and lakes*), shared: `warped` asks whether the displaced point is land, `moved` samples a field there bilinearly (`climate.sample`). `compose` moves the crust's ages, thickness and `then`, the shelf width, the uplift and the depression (18a), so a trench stays along its warped coast and a root under its range.
- Drawn continents warp nothing (19a): `at` is None and every field is as before. The plates, boundaries and `crust/` grids keep their simulated outlines; the warp lives in the DEM only (20a).
- **rc408 → `~/Dev/shamashtest/rc410`** (21a; Tectonics 1°, Terrain 0.1°): land 29.8% → 29.7%, 2.2% of cells change between land and sea, land p99 5171 → 5034 m, Terrain 355 / 360 s. The straight rifts across continents and the straight trench lines are gone; ranges and arcs follow wavy lines; the crust's blocks on the sea floor are broken up. Image: `~/Nextcloud/projekte/350 shamash/research/2026-12-09-rc5-boundary-warp-rc408-rc410.png`.

## Coast and lakes (2026-12-08, desktop 0.4.0-rc.4)

Step 4 of the proposal, the refine, decided as questions 1–7 under rc.4 in Obsidian "2026-12-05 shamash 0.4 plan" (1c: the coast now, the Remap later; the rest a) and the lakes question in the session (keep basins):

- **The coast is warped** (`dem.warped`): each DEM cell asks whether the point displaced by two fractal noise fields (6 octaves, frequency 8, seeds `seed + 4000` and `+ 5000`) is land. The fields are standardised, scaled by Tectonics' resolution (2a), so a coarser plate grid gets a stronger warp; displacements reach about three times it at the extremes. Only the reconstructed continents are warped; `--continents` (drawn) stay exact (3a). Plates, boundaries and crust keep the unwarped outlines (4a), and the warp lives only in the DEM (5a). On rc403 at 0.1°: 6% of cells change, the land share stays 29.3%.
- **`coast_distance` reads the land raster** (its shore cells) instead of the polygon's rings, for warped and drawn coasts alike; `rings()` is gone.
- **Closed basins stay** (`growth.eroded`): routing still crosses the depression-filled surface, but cells below their basin's spill level are neither eroded nor filled, and rivers entering a basin cut down only to its level. Before, every step filled all basins, so no lake survived the growth (rc341 13 lakes, rc402 and rc403 none). On rc403 at 0.5°: 94 basins deeper than 10 m instead of 25, 0.59% of the land, heights unchanged.

## Crust (2026-12-08, desktop 0.4.0-rc.3)

Step 1 of the proposal in Obsidian "2026-12-08 shamash tectonics research": the crust remembers what happened to it, across snapshots. Decisions are questions 1–21 under rc.3 in "2026-12-05 shamash 0.4 plan", all answered a. `crust.py`, run at the end of `reconstruction.build`, after Cortial et al. 2019:

- **The plates stay as drawn** (1a): the samples only record; outlines, frames and next/ are as before. The coast still comes from the drawn continents (2a).
- **Samples**: one per cell of an equal-area lattice at Tectonics' resolution (10a; core writes `resolution` into tectonics.json), 41 252 at 1°. Each keeps its home position in its plate's frame; a plate's samples are found by rotating a point into the plate's frame and looking up the lattice cell there (`owners`), which is exact. Binning moving samples back into fixed cells, as Cortial resample, left 27–36% of cells empty even inside rigid plates (two lattices aliasing), so that was not done.
- **Every 2 Myr** (3a): a sample on another plate's live sample is an overlap. Ocean goes under continent, older ocean under younger; continent against continent is a collision, the plate with more continent at the start overriding, and the crust that goes under is added to the overriding sample (conserved, 12a), capped at 70 km, the rest shared over the same plate's continent within a widening radius (`spread`). Ground no plate covers becomes ocean of age 0 on the plate beside it and rides away with it (20a), so ages grow away from the ridges. Thick crust thins back with e-folding time 50 Myr (17a, 21a; 25 Myr since rc.6, see *Mountain ranges refined*).
- **Heights** (`dem.compose`, 11a, 18a, 19a): land stands on its crust of 20 Myr before the present (Airy, 0.15 m per m beyond 35 km); the last 20 Myr of thickening is uplift for `growth.grown`, on top of the boundaries' uplift (collisions included again, 18a). Erosion may cut down to the normal-crust base, but while a cell has a root, 85% of what is cut rises back. Ocean depth from the samples' ages.
- **Across snapshots** (4a, 14a): `next/crust.npz` travels with next/ into the next snapshot's `seed/` (core's `next_snapshot` copies the folder); `start()` reads it by nearest sample, and the drawing decides the crust type.
- **Measured** on rc402 and the fresh `~/Dev/shamashtest/rc403` (two snapshots):
	- About half the continental samples are consumed in 200 Myr (rc402 12 079 → 5 664), most in the first 40 Myr, where generated plate boundaries cut through continents.
	- Crust lost beyond 70 km (no room on the plate): 1.45% and 0.03% on rc403's two snapshots.
	- Tectonics: 40 s at 1°, 3 min at 0.5° (4.6 s before).
	- Heights, rc403 at 1°, share of land above 3, 5 and 7 km: 3.2%, 0.57%, 0.14%. Earth's ETOPO sample (core/downloads/sample/etopo_5400.tif, land without Antarctica, latitude-weighted): 3.1%, 0.52%, 0. Thinning in 100 Myr gave 7.8%, 1.8% and 0.77% on rc402.
- **Gone**: `seafloor.age()` and its `polygonal()`; the CLI's `--initial-age` (the verbs `seafloor`, `boundaries` and `orogeny` read the crust's ages; build tectonics first). A phase without `next/crust.npz` is refused by Terrain (answer 5a: rebuild Tectonics).
- **Seen, not changed**: no lake survives the growth since rc.2 (it erodes a depression-filled surface; rc341 had 13, rc402 and rc403 none); a long straight step near the north pole in rc402's DEM; the polar strip; land above the 9 200 m clip in the strongest collisions (0.05% at 0.5°). `hydrology.lake_features` failed on a DEM without lakes (`numpy.split` of an empty array gives one empty part); fixed.

## Ranges grown from uplift (2026-12-08, desktop 0.4.0-rc.2)

Round 0.4's tectonics redesign, step one (plan "2026-12-05 shamash 0.4 plan", research note "2026-12-08 shamash tectonics research", Fabian's answers there). The profiles of `orogeny` drew collision plateaus as discs: the half-width grew with shortening (median 8 663 km on rc341) past `REACH`, where the nearest-sample search cut them off in a circle. Replaced, not kept beside (answer 3a):

- **`orogeny.uplift`**: collision, subduction and arc give an uplift *rate*, after Cortial et al. 2019 (`u0 f(d) g(v)`): g = smoothed closing rate / `FASTEST_CLOSING` (100 mm/yr, their v0), capped at 1, the closing rate being the smoothed `shortening / duration`; f = (1 − ((d − peak)/width)²)², compact, well inside `REACH`, so no edge cuts it. `UPLIFTS` per kind (u0 m/yr, peak km, width km): collision 1.5e-3, 0, 500 (both sides); subduction 1.0e-3, 200, 300 (overriding side); arc 2.5e-4, 150, 150 (overriding side), multiplied by `islands` (1.6 × max(noise, 0), `ISLAND_FREQUENCY` 20, 3 octaves): without it every arc emerged as a continuous ribbon. Cortial's own u0 is 0.6 mm/yr; ours are higher because the grid's drainage areas are larger than their 35 km samples'. Their collision is a one-off bump around the terrane, never eroded: not copied.
- **`orogeny.depression`**: trenches (subduction, arc), rifts and transforms keep their direct profiles, blurred as before (answer 12a). Ridges stay `seafloor`'s age-depth.
- **`growth.grown`**: from the base (coast rise, shelf, slope, age-depth floor, plain noise), 20 Myr (`GROWTH`, fixed, answer 11a) in 1 Myr implicit steps: add uplift × dt, Priority-Flood, Rho8 receivers, uniform-rain drainage area, Braun & Willett's receiver-first solve with Cordonnier 2016's k (5.61e-7 /yr, m 0.5, n 1). Sea (z ≤ 0) is base level 0 and is not eroded; **land is never eroded below its base**, or the 450 m interior plateau would wear flat in 20 Myr. Islands of an arc emerge from the sea floor and are eroded down to just above 0.
- **Heights depend on resolution as res^−0.24** (p99 of land; p99.9 −0.28), measured at 1, 0.5, 0.25 and 0.1° on rc341's snapshot: finer cells resolve steeper channel heads. k is scaled by (`REFERENCE_RESOLUTION` 0.5 / res)^`RESOLUTION_EXPONENT` 0.25; after it p99 is 2 976 / 2 942 / 2 966 / 2 976 m and p99.9 4 987–5 452 m at 1 / 0.5 / 0.25 / 0.1°. 0.5° is the anchor because its heights looked Earth-like (max 7 km). 16 cells of 6.5 M reach the 9 200 m clip at 0.1°, in the strongest collision.
- **Timing** (rc341 earth-5000000000): 0.5° 12 s, 0.25° 58 s, 0.1° 330 s (about 125 s of base, then ~9 s a step); the old DEM took 190 s at 0.1°. 1° 4.6 s, so core's 1° previews stay quick.
- **On rc341 vs the fresh rc402** (same seed, terrain at 1°): land 41.5% → 34.8% (continents 29%; the old profiles lifted shelf into land), p99 7 866 → 3 123 m, max 9 200 (clip) → 6 737 m.
- **Still open**: coastlines and plate edges keep the 0.5–1° staircase of the plates (the refine step, later); straight seams on the sea floor where the nearest trench sample switches lines; the valleys are rather parallel (no hillslope term); continental interiors get no uplift. `history` still feeds nothing; the crust simulation (proposal step 1) will replace where the uplift comes from.
- `dem.build(progress=)`: a callable `(done, total)` called after each growth step; core logs it as `(n/N) Myr of ranges grown`, which the server turns into a `progress` event. The CLI verb `orogeny` writes `uplift_mm_yr.asc` and `depression.asc` instead of `relief.asc`.

## Hydrology (2026-10-18, `hydrology.py`)

Rivers, lakes and runoff from a DEM and its climate, the DEM itself unchanged
(erosion is the next step). `hydrology.build` composes five modules, one
algorithm each: `depressions` (Priority-Flood), `drainage` (D8, topological
levels, accumulation), `runoff` (Thornthwaite PET, Fu/Budyko), `lakes` (a
single-level Fill-Spill-Merge water balance) and `rivers` (Strahler order,
polylines). What running it established:

- **Timing, numpy only**: ea at 0.1 deg 7.8 s (flood 3.4, drainage 1.4,
  runoff 0.9, lakes 0.3, writing 1.8), Earth from ETOPO 14.6 s. The first
  spike flooded all 6.5 M cells with heapq in 49.8 s, 83% of the pops ocean:
  seeding the coast and flooding land only, over `array`/`bytearray` buffers
  instead of numpy scalars (each numpy element access boxes a Python object),
  is what made it 3.6 s. Accumulation and the Strahler pass go level by level
  (`drainage.levels`: a breadth-first search up from the roots, ~400 levels
  on ea), so no Python loop visits every cell.
- **Every land cell drains** to a strictly lower receiver on the
  epsilon-filled surface, and accumulated land area arrives at the sea exactly
  (checked on ea). Neighbours wrap in longitude and cross each pole.
- **Water balance on ea**: runoff ratio 0.42 (P 437, PET 573, E 253 mm a
  year; Earth's land is ~0.35-0.4), lakes 1.9% of land (Earth ~2%), 106
  terminal lakes, 18 salt flats, the largest river 18 400 m3/s.
- **On Earth's real relief** (ETOPO 2022 averaged to 0.1 deg, climate from
  climate.py): the Amazon, Orinoco, Parana, Nile, Niger and Zambezi drain to
  the right coasts; Victoria, Tanganyika, Malawi, the Sudd, Chad and the
  Altiplano come out where they are. Wrong: the Congo's Cuvette Centrale
  fills into one large lake, since its outlet gorge (Livingstone Falls) is
  narrower than a 11 km cell and averaged away, and some Saharan depressions
  hold lakes because the modelled climate is wetter there than reality. The
  largest river carries 43 000 m3/s (the real Amazon 209 000: the climate's
  known dry tropics, plus PET held at 13.5 cm a month from 26.5 C).
- **Flats make straight parallel rivers.** Priority-Flood+epsilon drains a
  flat along the flood front, so a perfectly flat terrace grows hatching: the
  sample Earth's 8-bit height.png (80 m steps) turned the Amazon into a lake
  crossed by parallel channels, which real heights do not. orogen's own DEMs
  are noisy 16-bit and show it only on smooth coastal ramps. Barnes et al.'s
  flat-resolution algorithm (Computers & Geosciences 62:128-135,
  https://doi.org/10.1016/j.cageo.2013.01.009) is
  the fix if that matters.
- **Sea is everything at or below 0 m**, the project's rule (the map and
  Blender use it too), so the Caspian is sea here.

## Erosion and deposition (2026-10-18, `erosion.py`)

The DEM carved by rivers and glaciers, eroded sediment deposited downstream,
on a copy of the terrain. One algorithm: Yuan et al. 2019's erosion and
deposition law (https://doi.org/10.1029/2018JF004867, after Davy & Lague 2009,
https://doi.org/10.1029/2008JF001146), dh/dt = -K (pA)^m S + G Qs / (pA), solved
implicitly receiver-first as Braun & Willett 2013
(https://doi.org/10.1016/j.geomorph.2012.10.008) with Qs from the previous of
`ITERATIONS` Gauss-Seidel passes, and Hergarten 2021's glacial erosion
(https://doi.org/10.5194/esurf-9-937-2021): the same law on the ice flux, with
meltwater eroding the rest. Yuan et al.'s full text was blocked to automated
fetching; the law is assembled from the abstract and citing papers (its steady
state (1 + G/p)^(1/n) checks out), and **the discretisation is ours**. What
calibrating it on ea (2 Myr, 10 steps) established:

- **The cell's own sediment must be implicit.** Taken from the last iterate,
  its deposition term has the coefficient G a / A_w, above 1 in dry headwaters,
  and every pass amplified it: 10^18 m of incision. Solved together with the
  stream-power term, h' = ((1 + b) h + F h'_r + D_up) / (1 + F + b) with
  b = G a / A_w, every coefficient is positive.
- **Mass has to be guarded three times.** Deposition of upstream sediment is
  capped at what arrives (a cell cannot hold more than reaches it); stream
  power may only lower a cell (min with the deposition-only height: after a
  receiver aggrades above its donor, the implicit average would pull the
  donor up out of nothing); and lakes take only positive sediment (negative
  iterates dug a lake bed to -13 000 m). The accounting is redone from the
  final surface: eroded = deposited + exported to the sea + overflowed from
  full lakes, to 0.06% on ea; the rest is the epsilon lift of flats the flood
  adds (394 km3 a step on ea).
- **Base level is sea level, not the sea floor.** Coastal cells drained into
  sea cells at their depth; sea counts as 0 m, and land stays at
  `LOWEST_LAND`, so erosion never turns land into sea.
- **Gauss-Seidel does not converge cell by cell** (the last pass still moves
  some cell ~60 m), but 3, 5 and 10 passes give the same landscape (lowering
  in mountains p90 184 / 176 / 170 m) while more passes let the clamps leak
  (residual 4% at 10): `ITERATIONS` 3.
- **D8 combs, Rho8 and diffusion do not.** Plain D8 carved straight parallel
  grooves along the grid's eight directions. Linear hillslope diffusion at
  100 m2/yr hid them and blurred the mountains; 25 m2/yr kept the texture but
  not the grooves away; Rho8 receivers (`drainage.receivers` with a generator,
  Fairfield & Leymarie 1991) let channels branch. Kept: Rho8 + 25 m2/yr, a
  sub-grid proxy at 11 km cells, not a physical diffusivity (real hillslopes:
  ~0.01 m2/yr). Parallel gullies remain on long planar slopes, as they form
  on real ones.
- **Calibration**: `FLUVIAL_ERODIBILITY` 1e-7 /yr (A in m2, m 0.5): on ea's
  generated mountains over 2 Myr the lowering above 1500 m is median 31,
  p90 180, p99 736 m, the deepest valley 3.5 km, 2% of land raised by over
  10 m; valid for 0.1 deg cells only (slopes are cell-averaged). Glaciated
  22.5% of land (ea's climate: EF 17.4%, ET 17.4%). 73 s.
- **On Earth's real relief** (ETOPO, same parameters) the change is small, as
  it should be on already eroded relief: median 2, p90 60, p99 402 m above
  1500 m; basins fill (19% of land raised over 10 m); 43% glaciated, the ice
  sheets' surfaces counted as land and the climate's Arctic too cold. 110 s.
- Sediment reaching the sea is lost; marine deposition and coastline change
  are not modelled. Implicit steps are stable at any length but not
  step-independent (Braun & Willett's own caveat): 0.5 Myr in 2 steps carved
  1.4 km.
- **An area of interest** (2026-10-19, `aoi`: polygons in GeoJSON coordinate
  form, `[[shell, *holes], ...]`, so shamash-core passes what it reads from
  a GeoPackage without importing shapely) limits erosion to itself. Since
  2026-10-20 it is one feature of the body's areas.gpkg, chosen by fid (see
  *Areas* below). Each step's change is weighted by `Grid.area_weight`,
  clip(2 box_mean(inside) - 1, 0, 1) over `grid.AREA_TAPER` (50 km at the
  equator; it was `erosion.AOI_TAPER`): exactly 0 everywhere outside
  the polygons, so the rest of the DEM is bit-identical (checked on ea with a
  polygon QGIS wrote), ramping to 1 inside the edge. Per step, not once at
  the end, so rivers entering the area see the uneroded ground outside it.
  Drainage and the flood stay global. Sediment to the sea and past full
  lakes cannot be attributed to the area, so the balance leaves them out and
  reports `aoi_share_of_land` instead. Where incision is strong a 50 km
  taper still reads as an edge: draw the area around a whole range.

## Sand seas and dunes (2026-10-19, `deserts.py`)

Where sand seas (ergs) lie and which dunes their winds build, as a guide for
drawing; real dunes are sub-grid at 11 km cells, so nothing here changes the
DEM. One algorithm: an erg is land whose Köppen class is BWh or BWk, whose
slope (smoothed over `SLOPE_REACH`) is under `ERG_SLOPE` and whose local mean
height is below the regional mean (`BASIN_REACH`), sand collecting in
basins; a majority filter over `MAJORITY_REACH` and `MIN_ERG_KM2` clean it.
Its wind regime comes from the two solstice wind files `climate.py` writes,
drift potential proportional to U^3 per arrow (Fryberger & Dean 1979, no
threshold velocity): RDP/DP over 0.8 is transverse, from 0.3 linear, below
star (the commonly quoted cut-offs, not checked against the paper), and the
crest trend maximises the gross bedform-normal transport (Rubin & Hunter
1987). What running it established:

- **Slope alone does not transfer between worlds.** ea's generated
  interiors are smooth plateaus: under 1.5 m/km covers 84% of its BW land,
  against 34% of Earth's (ETOPO). Adding "lower than the region around it"
  gives ea 37% and Earth 24.5% of the arid land; real sand seas cover about
  a fifth to a quarter of the world's deserts (an often quoted figure, not
  checked). Comparing the cell itself with the regional mean made ea's ergs
  Swiss cheese (its noise detail flips the test cell by cell); comparing the
  local mean and a majority filter made them coherent.
- **On Earth** (ETOPO heights, climate.py's climate): 26 ergs. Right: seven
  across the southern Sahara and Sahel, the Rub' al Khali, the Thar, the
  Kalahari, the Great Sandy and Tanami. Wrong where the modelled climate is:
  the central Saharan sand seas (Grand Ergs, Libya) are missing because the
  model is too wet there, and false ergs sit in Bolivia's lowlands, the Gran
  Chaco, Manitoba and Minnesota, on the Volga and in Bangladesh (no
  monsoon). The Taklamakan is missing.
- **Every erg comes out transverse, RDP/DP 1.00, crests at 150 deg in the
  north and 30 deg in the south.** climate.py's surface winds keep one
  direction per circulation cell (a fixed cross-isobar angle), and both
  solstices fall in the same cell, so there is no bimodal regime to classify.
  The classifier itself is tested on synthetic winds; it will show linear and
  star dunes as soon as the winds vary (monthly winds, or topographic
  steering, would be climate.py's job). ea has no axial tilt, so its seasons
  are identical anyway.
- **That reason is incomplete, measured 2026-11-01**, after `itcz_reach` 1.0
  gave the winds a real seasonal reversal. On the sample Earth at 0.1 deg
  the Thar erg (68.6 E, 25.2 N) now blows 240 deg in summer and 60 deg in
  winter - exactly opposed - and it is still classified transverse. Three
  things pin the ratio at 1.00, none of them the circulation cells:
  - **`drift()` reads the arrow drawing, not the wind field.** It parses
    `winds_northern_{summer,winter}.geojson`, which `climate.arrows()`
    writes every `ARROW_SPACING` (5 deg) for display and which omits still
    points by design. A model input should not be a display layer.
  - **Most ergs are smaller than that spacing.** 20 of 26 contain no arrow
    start at all and fall through to `winds_over`'s nearest-point branch, so
    **24 of 26 classify from exactly two vectors**, one position's summer and
    winter pair.
  - **DP is proportional to U^3, which annihilates the weaker season.** At
    the Thar, winter DP is 0.01 against summer's 203, so the resultant is
    0.99993 of the total and rounds to 1.00. Across the 26 ergs the weakest
    season's share of total DP falls to 3e-5.
  The conclusion drawn from that, that the fix is in `drift()` and no
  change to the climate can move the ratio, **did not hold up (measured
  2026-11-02)**. climate.py wrote its twelve monthly wind arrays as grids and
  `drift()` read every month over each erg's own cells. On the sample Earth
  (sample height.png at 0.1 deg, climate at 1 deg, 28 ergs) the result was
  byte for byte the same: all transverse, RDP/DP 1.00. Each erg's wind keeps
  one azimuth all year (60, 240 or 300 deg). Only the Chaco erg sees a
  reversal, for one month, and it scores 0.99992. The original reason
  stands: the circulation cells give each place one direction, so the dune
  types need winds that vary within a cell (topographic steering, a thermal
  low), not a different reader. The change was reverted, since it cost 13 MB
  of grids per body and 0.5 s and changed nothing.
- **Timing**: ea 0.9 s, Earth 0.6 s at 0.1 deg.
- **Cell boxes must share their edges exactly.** Built as centre +- half,
  neighbouring boxes differed in the last bits (only 38% of edges matched at
  0.1 deg; at 1 deg they are exact in binary, so tests there cannot see it),
  and `coverage_union_all` silently returned every cell as its own polygon:
  34 412 one-cell "ergs", and every lake in hydrology's lakes.geojson since
  2026-10-18 was a MultiPolygon of cells, 2857 of Earth's 4744 invalid.
  `Grid.cell_boxes` computes every edge from integer indices; lakes use it
  now. `plates.cell_boxes` built them the old way until 2026-10-22, rescued
  by `make_valid` and `tiling.parts` only where the resolution is exact in
  binary: at 3.6 deg (Fabian's saturn test) the plates covered 3.8% of the
  globe and the continents 1.7%, at 0.7 deg 0.3% and nothing. It calls
  `Grid.cell_boxes` now; the output at 0.5, 1, 2, 2.5 and 4 deg is
  byte-identical to before (hashed), so earlier layouts do not change.
  shamash-core's `Generate.test_a_resolution_inexact_in_binary_still_tiles_the_globe`
  pins it.

## Cities (2026-10-19, `suitability.py`, `settlements.py`)

M6a of shamash-gui's *Draw Networks*: where cities lie and how large they
are; roads are M6b. Two algorithms: `suitability` scores every cell for a
recipe of factors, `settlements` places Zipf-sized cities on the score. Both
run on one 0.25 deg grid (`settlements.NETWORK_RESOLUTION`), the DEM
coarsened by `climate.regrid`: cities need no 11 km precision, the roads of
M6b will route on the same grid, and coast distance alone took 7 s at 0.1 deg
on Earth. What calibrating against Black Marble's night lights on Earth
(ETOPO relief, climate.py's climate) established:

- **Night lights must be thresholded.** The cached Black Marble draws land
  as a grey base, brighter over deserts and ice, so ranking raw brightness
  measured the base map (coasts came out negatively correlated). The share of
  pixels above 120 per 0.25 deg cell, "lit" over 5%, is the target: 6.3% of
  habitable land. Spearman ties on the dark majority; AUC (the chance that a
  lit cell outscores a dark one) and the lit share among the top-ranked cells
  are the measures.
- **Plant productivity is the wrong base.** The Miami model (Lieth 1975,
  constants verified in Adams et al. 2004's Table B.3) peaks in the hot wet
  tropics, and cities piled into Borneo, Venezuela and the Gulf of Guinea:
  19-20% of its top 1% of cells are lit. A cultivable climate after the form
  of Ramankutty et al. 2002 (growing degree days times the moisture index
  AET/PET, each a ramp; their constants paywalled, ours instead) saturates
  in both temperate and tropical land: 29% lit in its top 1%. Miami is gone.
- **Factors are bounded bonuses, not requirements.** score = prod (FLOOR +
  f)^w. With FLOOR 0.01 a cell far from the coast lost a factor 35 and no
  city was more than 120 km inland, where 59% of lit cells are. FLOOR 0.3
  bounds each factor to 4.3^w, so the weights set importance: fertile 3,
  coast 0.5, river 0.5, flat 0.5, lake 0.25. Coast 1 would put 21-25% of
  cities on lit ground but only ~20% inland; coast 0.5 gives 14-17% lit and
  ~55% inland. Night lights over-weight rich coasts, so the inland share won.
  Flatness and lakes add nothing on Earth at 0.25 deg (the modelled lakes
  include false Saharan ones); they stay at small weights so cities on
  invented worlds keep off peaks and like shores.
- **Weighted chance, not the best free cell.** Placing each city at the
  argmax fills the top regions and leaves the rest empty. Each city draws
  its cell with probability proportional to score^`CONCENTRATION` (4: 30-34%
  of cities lit over three seeds, argmax 34%, 2 gave 26%), outside the
  exclusion disc of every city placed before it, `spacing` km x
  (P/P1)^`MARKET_EXPONENT` (0.5, market area proportional to population;
  heuristic). Fixed cities go first, at their own positions.
- **On Earth** (100 cities, seed 0): the Midwest, Europe, the Middle East,
  south-east Australia, eastern China, and many in the Amazon and Congo
  basins. Wrong with the climate: India nearly empty (no monsoon, so dry),
  false cities in Kazakhstan, and the wet tropics over-settled because
  cultivability saturates there while real populations are thin.
- **A DEM coarser than the grid is sampled, not binned** (2026-11-03). `climate.regrid` sums every fine cell into the coarse cell holding its centre, which needs the fine grid to be finer: a 1 deg DEM on the 0.25 deg network grid filled 1 cell in 16, the other 15 came out NaN and so sea (an all-land globe read 6.2% land), and the land left was isolated dots no road could join. The sample Earth at 1 deg had 0 roads and 54 of 100 cities unconnected. `climate.sampled` gives each grid cell the DEM cell it lies in when the DEM has fewer rows than the grid; now 20 highways, 47 roads, 66 tracks, 4 unconnected. A finer DEM takes the old path unchanged.
- **Timing**: Earth 6.7 s, ea 5.7 s (STRtree point queries for lakes; a
  union of Earth's 68 000 old per-cell lake polygons took 3.8 s).

## Roads and sea lanes (2026-10-19, `networks.py`)

M6b: the network between the cities `settlements` placed, on the same 0.25
deg grid. One multi-source Dijkstra from every city at once gives each cell
the city cheapest to reach it from; the regions are a Voronoi diagram in
travel cost and their adjacency is the road graph, each edge through the
cheapest border crossing and traced back to both cities. Gravity flows
between every pair of cities, routed along the cheapest chain of edges, set
each edge's traffic and class (exponent 2 on cost, a later convention; Zipf 1946 used 1). What running it on ea and Earth established:

- **One flood, not one per city**: all land and sea at 0.25 deg (1 M cells)
  floods in 2.0-2.5 s with `array` buffers;
  a search per city would have taken minutes.
- **Cell-averaged slopes do not stop roads at mountains.** 1000 m over a
  28 km cell is a 3.6% grade, which Tobler barely penalises, and the
  Levant-Caspian highway crossed the Caucasus head-on. The relief inside
  each cell (the standard deviation of the 0.1 deg DEM, `relief`: Caucasus
  509 m, Alps 218, the Hungarian plain 4, Tibet's smooth plateau 69) is the
  fix: cost x (1 + relief / `RELIEF_SCALE`). The highway now takes the Black
  Sea coast between the ranges and France's route loops north of the Alps.
  `HEIGHT_SCALE` and `RELIEF_SCALE` are calibrated by eye, not physical.
- **Water is freight cost, not speed.** Boats at 8 km/h against 5 on foot
  made rivers only 1.8x better, but trade by water was several times
  cheaper than overland: river and sea cost `RIVER_SHARE` 0.25 and
  `SEA_SHARE` 0.1 of flat ground per km (heuristic; historical cost ratios
  not checked against a source). Costs are hours on flat ground.
- **Sea is entered only at harbours.** Each port also seeds the nearest
  water cell within `HARBOUR_REACH` cells, `HARBOUR_HOURS` (12) from its
  city; otherwise water and land never meet, so the land and sea regions are
  separate and every sea edge links two harbours. Lakes count as water, so a
  port on a lake gets its harbour there.
- **Lanes are straightened by line of sight** ("string pulling"): from each
  vertex of a lane's water stretch, jump to the farthest later vertex whose
  straight segment stays on water. The eight-direction grid otherwise drew
  every lane as staircases of 0, 45 and 90 deg.
- **On Earth** (M6a's 100 cities): 27 highways, 62 roads, 89 tracks, 8
  lanes, 41 edges mostly along rivers, 6 island cities unconnected. No lane
  in the Mediterranean: placement put only one city on its sea coast
  (Valencia); the "Algiers" is 150 km inland and a port on a modelled lake.
  Long tracks cross empty interiors between distant neighbours where the way
  round takes more than 1.3 times as long or does not exist; they stay the
  lowest class. The counts here are from before `without_detours`.
- **Timing**: ea 5.6 s, Earth 4.6 s, on top of the settlements.

## Objects and night lights (2026-10-19, M6c)

- **Objects** are placed by `settlements.place_objects` with the cities'
  machinery: a recipe `{count, spacing, weights}` per kind is scored by
  `suitability.score` (with `city` now the proximity to the placed cities)
  and drawn by weighted chance (`drawn`, shared with the cities) outside a
  disc of `spacing` km around every object of the same kind. Kinds do not
  exclude each other, and each kind has its own generator seeded from the
  seed and `zlib.crc32` of its name, so adding or removing a kind moves no
  other kind's objects. Seeding by its index in the sorted recipes did not
  (a mutation probe showed the tests could not tell); Python's `hash` of a
  string changes between runs. On ea: 30 mines (steep 1, high 1, city 0.3)
  land on scarps and ranges near cities, 12 temples (high 0.5, river 1,
  arid 0.5) spread 400 km apart. Objects score 0 where cities do (water,
  ice), so a recipe cannot put anything on the sea.
- **Night lights** (`lights.py`): a Gaussian glow per city on an RGBA image
  of the map's width, the radius from `GLOW_KM` 20 km to 120 km for the
  largest by the square root of population (area with population), the
  peak alpha from `DIMMEST` 0.5 to 1, stretched east-west by 1/cos(latitude)
  so it is round on the sphere; highways faintly (`HIGHWAY_ALPHA`), stamped
  with `hydrology.stamp`. The first version (30 km for the largest) left
  most cities at 1-8 px on a 10 000 px map, invisible. A stylised depiction:
  real night maps also show the scatter of small towns, here there are as
  many lights as cities.
- Verified through Blender: the exported night channel carries every city
  at alpha 140-160, and Blender's night side shows them, but at the scene's
  daylight exposure only the larger ones (core's `NIGHT_FRACTION` 0.05).

## Areas (2026-10-20)

Fabian's request: every per-body algorithm runs either globally (the default,
byte-identical to before) or inside one feature of shamash-core's
`<id>/areas.gpkg`, chosen by fid. Core reads the polygon and passes it on as
`area` (GeoJSON coordinate form, like erosion's `aoi`); `area=None` takes
exactly the old code path. Two meanings, decided with Fabian:

- **Change only inside, keep the rest bit-identical**: `dem.build` and
  `erosion` (unchanged, only the weight moved to `grid.py`). The terrain is
  composed globally as before (it comes from the plates, and composing part of
  it would not be cheaper), then blended into the DEM already in `out` with
  `Grid.area_weight`, the taper erosion uses. With no DEM there, or one at
  another resolution or elevation range, `previous` refuses: there is nothing
  to keep. **The 8-bit twin is kept by its own grey values outside the area,
  not recomputed**: recomputing it from the 16-bit heights read back moves a
  cell whose height lay just above an 8-bit step down to the step itself
  (16-bit quantisation), and `png8_grey`'s ceil/floor then gives the other
  grey. The 16-bit file round-trips exactly (grey / 65535 and back is the same
  integer), so it needs no such care. `write_png8` was split into `png8_grey`
  and `write_grey8` for this; the global output is unchanged.
- **Compute everywhere, replace the results inside, keep the earlier run's
  outside**: `hydrology`, `deserts`, `settlements` (and through it the roads and
  lights, which read the merged cities). Catchments, winds and routes cross any
  border, so nothing is computed locally; the area decides what is kept. This
  lets a continent get its own settings run by run. No earlier run in `out` is
  a printed note and nothing outside (core logs a WARNING).
  - Vector layers go through `grid.on_one_side`: a feature wholly on the
    wanted side is kept untouched (so a kept feature is byte-identical in the
    GeoJSON), one across the border is cut with shapely, one only touching
    the border counts as outside. Without the touching rule, a half kept by
    one area run was cut again by the next, re-noded with its ring starting
    elsewhere (a mutation probe catches it). Cut lakes and ergs get their
    `area_km2` recomputed on the sphere by `equal_area_km2` (Lambert's
    cylindrical equal-area projection, exact for cell-edge polygons).
  - Rasters (water.png, runoff_mm.asc) are merged by cell centres inside the
    polygon, on their own grid. Rasterising at the map's width is the slow
    part: 0.7 s at 3600 px, 4.9 s at 10 000 px for a rectangle (measured on
    Windows).
  - Ergs keep their numbers; new ones are numbered after the highest kept, and
    their crests follow. deserts.json's `erg_km2` sums the merged ergs while
    `arid_km2` stays global.
  - `settlements`: cities and objects outside the area are kept, new ones are
    drawn only inside (the score is 0 outside) and keep the market radius of
    every kept city (`place(around=)`) and the spacing of every kept object of
    their kind. A fixed city (cities.gpkg) is placed when it lies inside or
    the earlier run did not have it, so one added outside since is not lost
    and one kept is not doubled. The area gets its own Zipf series (`cities`,
    `largest`), so ranks are renumbered over the merged list. A fixed city
    moved in cities.gpkg outside the area stays at its old place too until a
    global run.
- **A new DEM in an area** (2026-11-03): `dem.build(area=, fresh=True)` blends the area's terrain into `sea_level()` (heights 0, their 8-bit greys) instead of the DEM already in `out`, so nothing earlier is needed and outside the area is sea level; `--fresh` on the CLI's `dem`. Without an area `fresh` changes nothing.
- **Not climate**: an energy balance and moisture transport are global, so a
  regional climate does not make sense. It is rebuilt globally on the changed
  DEM.

The CLI's `--aoi` now reaches dem, hydrology and deserts too; settlements reads
`area` from input.json, which core writes only when an area is set.

## Texture (2026-11-20, `texture.py`; redrawn 2026-12-09, desktop 0.4.0-rc.5)

**Plant colour (2026-12-17, shamash round 0.4.8 rc.7)**: `plant_coloured(planet["plant_color"])` gives a function that turns a colour to the plant colour's hue; `ground` applies it to the `MOISTURE` stops from `GREEN_FROM` (0.6) up and to `BOREAL` (Fabian, after rc.7: the boreal forest stayed green under a red plant colour; it keeps its darker shade, since only the hue changes), keeping each stop's lightness and scaling its saturation by the plant colour's, so a grey plant colour gives grey vegetation and Earth's own (#B3F49A) stays close to the neutral palette; without a `plant_color` every colour is unchanged. `SETTINGS` records `vegetation` (core decides whether to pass the colour). Taking the plant colour's own saturation as well made Earth's vegetation garish ((69, 193, 21) against the neutral (138, 132, 76)), so only its hue and vividness are used.

The brief's Texture layer: "experimental and not based on real science", a colour map in shades of green, yellow, brown and blue, which shamash-core links under what is painted in map.svg and map.psd. **Everything here is heuristic**, chosen by eye against TropoPlate's public screenshot (WTmJMh, `~/Nextcloud/projekte/350 shamash/research/2026-12-09-rc5-texture-tropoplate-vs-rc407.png`); the moisture index is Thornthwaite's, nothing else is cited because nothing is measured. Decided as questions 10–16 under rc.5 in Obsidian "2026-12-05 shamash 0.4 plan", all a.

- **Ground** (`ground`, on the DEM grid, `GROUND_ROWS` rows at a time): the climate's three temperatures are brought to sea level on the climate grid (`at_sea_level`: plus the lapse rate times the land height the climate used, `climate.regrid`, as `runoff.downscaled` does), interpolated bilinearly to each DEM cell (`climate.sample`) and lowered to the cell's own height; rain is interpolated. The moisture index rain / Thornthwaite PET (`runoff.potential_evaporation`) picks the colour on `MOISTURE`, interpolated in its logarithm, from sand (0.05) through ochre and olive to green (1) and rainforest (4). Then, each a share ramp: cold winters (`WINTER_COLD`, coldest month 0 to −20 °C) pull wet ground to `BOREAL` and dry ground to `COLD_DESERT`; a cool summer (`TUNDRA_FROM`, warmest 10 to 4 °C) to `TUNDRA`; steep ground (`ROCK_SLOPE`, 0.03–0.10 m/m at `ROCK_RESOLUTION` 0.25°, scaled by (res / 0.25)^−`ROCK_EXPONENT` 0.25, since finer cells are steeper) to `ROCK`; a summer below freezing at the cell's height (`SNOW_FROM`, 3 to 0 °C) to `SNOW`. The Köppen classes are no longer read: since they are per DEM cell (rc.5) a colour per class drew every class boundary as a sharp line. Answers 10a, 13a.
- **Sea** (11a): `SEA`, a depth ramp from a turquoise fringe (0 m) over the shelf (200 m) to deep navy (6000 m). Deeper than `SHELF_DEPTH` the colour and the shading take the sea floor smoothed over `SEA_SMOOTHING_KM` (two box means, `sea_floor`), so the crust's 1° blocks do not show; the shelf keeps its own depths. The floor is hillshaded at `SEA_EXAGGERATION` 4, weighted `SEA_SHADING` 0.5 of `shading`.
- **Sea ice** (12a): the climate's `sea_ice_months.asc` (land filled from the sea beside it, one box mean), plus the brightness noise (`ICE_NOISE` months at noise 0.5) so the edge is not the 1° grid, then `SEA_ICE` from 3 to 6 months (`ICE_MONTHS`). The climate's ice reaches too far (*Sea ice*: the south 1.6× too large), and the texture shows it.
- **Relief shading** on land: `hillshade`, a Lambertian hillshade on the DEM grid (east step shortened by cos latitude, held at 0.05), the sun at `azimuth` and 45° altitude, `VERTICAL_EXAGGERATION` 20 (at 11 km cells real slopes shade almost flat), normalised so flat ground is 1. `shaded` is the general form; `relief.py` uses `hillshade`.
- **Noise**: two pairs of seeded value-noise lattices (cells of 64 and 16 px) give brightness (±`noise` · 0.2) and a pull toward `DRY_TINT` on land; `numpy.random.default_rng(seed)`, so a seed repeats byte for byte.
- **Lakes and rivers** (14a, `water_mask`): hydrology's lakes.geojson (lakes and terminal lakes, rasterised per lake over its bounding box) and the rivers of rivers.geojson carrying at least `RIVER_DISCHARGE` 1000 m³/s (the top ~8% of segments on rc407), stamped with hydrology's widths, in `LAKE`. Every river stays in Hydrology's own layer. A hydrology folder with water.png but without the GeoJSONs (older builds) falls back to water.png, nearest-neighbour.
- **Saturation**: mixed with its luma by `saturation` / 0.8 (the palette as designed at the default).
- `SETTINGS` (`seed`, `noise`, `shading`, `azimuth`, `saturation`; 15a, no new ones) are shamash-core's map.yml `texture` section; `orogen texture DEM OUT --planet climate/planet.json --water water.png --map-width W --set key=value` runs it alone. It reads the climate's temperature, precipitation and sea-ice grids and planet.json's gravity, heat capacity and ocean. Writes texture.png (opaque RGBA, the map's width) and texture.json (settings, seconds).
- **Timing**: rc407 (0.25°) at 2048 px 2 s. rc408 (the same world, Terrain at 0.1°) 8 s at 2048 px, 22 s at 7200 px; the ground is computed on the DEM grid, so it costs with the DEM, not the image.
- **Seen, not changed**: the climate's sea ice reaches about 55° (*Sea ice*), so the texture freezes much of the high-latitude sea; the southern polar land is tan, not ice (warm south pole, question 7 under rc.5); long straight sea inlets along the unwarped plate boundaries (rc.4's 4a) read clearly in the new colours.

## Checked against Artifexian's rules (2026-11-05, `scripts/check_rules.py`)

Step 1 of the plan built from Artifexian's *Worldbuilder's Log*
(`~/Dev/artifexian-transcripts/plan.md`): his hand rules, with numbers,
for what this package computes, used as a measurement before later steps
change the physics. `python scripts/check_rules.py BODY_DIR` reads what a
project already wrote and prints ours, his target and a verdict per row;
it exits 1 only for a missing input file. His numbers are his and not
literature, so each constant names its log. Fixing what it finds is later
work.

- **Rain reach** walks inland along the coast normal from every coastal
  land cell until the Köppen class turns B; coasts are onshore, offshore or
  parallel by the nearest solstice wind arrow (cosine 0.5). A walk that
  reaches the sea still wet counts as reaching the target if it got that
  far, and is left out if it did not (too short to decide); dropping those
  walks first biased the median towards dry coasts (612 km onshore on
  Earth, against 1056 km counted properly).
- **Sample Earth** (`map init earth`, the sample height.png as dem.png,
  climate and hydrology at 1 deg): onshore 1056 km against his 2000,
  offshore and parallel ok, endorheic 10.0% (≤ 20%; Earth's often quoted
  ~18% is not checked, and the Caspian is sea here), sea ice in summer at
  70.5 N and 61.5 S (his 80), in winter at 57.5 N and 55.5 S (his 70),
  reaching 39.5 S. That far edge is the Patagonian shelf frozen in winter,
  a model error; Azov, the northern Caspian and Bohai, which freeze in
  reality too, are the 38-46 N cells. His sea-ice numbers describe the
  Arctic: the Antarctic coast lies near 70 S, so a summer edge at 80 cannot
  happen there.
- **lesse** (5 deg climate, tilt 60.4 deg): onshore coasts already arid
  (0 km), endorheic 21.0%, land 35.7% against `continental_fraction` 30%
  (the DEM-vs-continents gap noted under *Generated plates*), sea ice to
  2.5 deg from the equator. Rules tuned on Earth's tilt do not transfer to
  a high-obliquity world; read its rows as description, not verdicts.
- **Continentality and baseline** (2026-11-05), from Ross B Geo's
  *Manual Temperature Mapping* (the guide behind Log 33, which has no
  transcript; Fabian's copy in `~/Dev/artifexian-transcripts`): zones from
  latitude, continent area and the land run to the sea, Table 1's swing
  per zone and latitude band, and the baseline profile (the global mean at
  40 deg, -0.7 C per degree poleward, +0.5 equatorward). The guide holds for
  a tilt of 15-35 deg, so the rows read `planet.json`'s `obliquity_deg`
  (core writes it since 2026-11-05; an older climate prints "rerun shamash
  map climate") and print "out of scope" outside it; a retrograde spin
  swaps west and east.
  - **Zones are the guide's rules at the midpoints of its ranges**,
    measured as land runs along the grid's rows and columns (west run
    350 km, coast 175 km, run 2000 km, continent 4.5 M km² between 35 and
    70 deg for subcontinental; 10 M km² above 35, 40 deg or 35 with 1000 km
    to the equatorward sea, west run 1850 km for continental; 50 deg, west
    run 4000 km and east run 140 km for hypercontinental). Continent area is
    counted **per hemisphere**: Africa joins Eurasia through Sinai, and
    southern Africa took Eurasia's area as a subcontinental stripe at 33 S.
    Left out: the warm-current extension of the hyperoceanic zone, bights,
    shifts by warm seas and lakes, the 600-700 km warm-sea case on east
    coasts. Row-wise runs leave one-cell streaks where a single row crosses
    a lake or bay (Hudson Bay, Arabia). `check_rules.py BODY_DIR ZONES.asc`
    writes the mask. On the sample Earth it follows Rivas-Martinez et al.
    2015's map: Siberia hypercontinental, the Canadian and US interiors
    continental, the Sahara subcontinental, western Europe, India and
    Australia oceanic, Amazon and Congo hyperoceanic. Antarctica comes out
    oceanic, where the map has it continental: the guide's area rule only
    counts land between 35 and 70 deg.
  - **Sample Earth**: every hyperoceanic and oceanic band ok. Interiors
    overshoot at 30-50 deg (continental 30-40: 51.6 C against 27-36;
    hypercontinental 50-60: 67.7 against 48-57; Irkutsk 31.4 / -45.5 C,
    against roughly 18 / -18 recalled, not checked) and undershoot at
    60-70 (hypercontinental 26.5 against 51-63), where summers freeze:
    Oymyakon's warmest month is -6.5 C, against roughly +15, the known
    too-cold Arctic summer. Baseline ok to 40 deg; 60 N -9.6 against -1.7,
    80 N -27.0 against -15.7, 80 S -41.0 against -15.7 (the guide's line
    describes the sea-level Arctic; the Antarctic plateau sits at 3 km).
  - **lesse**: "out of scope: tilt 60.4", and before its climate was rerun
    the "rerun shamash map climate" line.
- **Not built**: upwelling is folded into the sea temperature and written
  nowhere.

## Motion for given plates (2026-12-14, core round 0.4.7 rc.6)

`plates.given_motion(planet, grid, seed, plates, wells=())` gives drawn plates (`{id: [rings, ...]}`, lon/lat, unwrapped) a motion like `generate`'s: the same flow (`flow_field`, factored out of `generate`: the noise potential, the wells, the stream function), each plate's cells fitted by `rigid_fit`, the spins scaled by `speed_scale` and capped by `held` (factored out of `moving`, with the fastest turn over 160°), answered as `motion.attributes` per plate. A plate smaller than a cell is fitted on the cell under its centre. A stagnant lid gives `{}`. `generate`'s output is byte-identical to before (seed 7, 1°, 2° and 4°, with and without wells). **A continent keeps its plate** (core round 0.4.7, answer 298a): `split_continents` puts a drawn continent whose `PLATEID1` names a plate of the drawing on that plate alone, instead of on every plate it overlaps. Only core's split writes such continents (a reverse run's frame as the first part's drawing, question 308); seeds, Next snapshot and imported land carry none and build as before. Without it the split's land drifted 5.8 % 20 Myr and 8.7 % 40 Myr before the split, with it 0.0005 %. The `drawn_at` of rc.6 is gone. The split it served is gone since rc.8 (*A moment of a phase*); continents carrying `PLATEID1` are still honoured.

## A moment of a phase (2026-12-15, core round 0.4.7 rc.8)

Answers 314–324 in Obsidian "2026-12-14 shamash 0.4.7": core's snapshots are moments anywhere on the timeline. `reconstruction.moment(phase, t, out, progress=None)` writes into `out` what `build` writes for the phase's end, at `t` Ma before it (0 ≤ t ≤ duration, else `ValueError`): `gplates/tectonics.json` (the phase's settings with `moment` and `phase`), `reconstructed/{plates,continents}_0Ma.geojson` (`snapshot()` at `t`), `next/` (the layout resolved by `ridges.next_state`, the crust) and `crust/`, and `orogen.json`. Terrain reads such a folder like a phase. `build` and `moment` share `drawn_phase` (the drawing, plates, continents, poles, `drawn_at`, slivers) and `crust_at`; `crust.simulate(..., until=t)` stops `t` Myr before the phase's end, keeping `then` `growth.GROWTH` before that moment (`span` = duration − until), and `crust.write` writes `crust/` beside the `next/` it is given. Checked: `build` on a reverse (rc478b) and a forward (rc475) phase is byte-identical in every file of `reconstructed/`, `next/` and `crust/`; `moment` at 0 equals the phase's `next/` and crust byte for byte in both, at 50 Ma (forward) its plates and continents equal the 50 Ma frames; four moments took 19 s at 4°. **`frame(phase, t)`** (rc.9) writes the plates and continents of one moment into the phase's `reconstructed/` (`write_frame`, which `build`'s loop calls too), for the server's frames between steps; a rebuild of the phase byte-identical to before (rc9), an on-demand 40 Ma frame identical to the built one.

## Details by module

Recovered from the comments and docstrings stripped on 2026-10-16, verbatim: what each module does, what each constant means (with its unit), what each function returns. Sources are cited as comments where they are used. Add a new note under the module it is about.

### `boundaries.py`

The present plate boundaries of a phase, sampled and classified.

Boundaries are where the plates of next/ meet -- the present with overlaps resolved and new seafloor shared along ridges, so the plates tile the globe. Every SPACING degrees along each, the two plates' velocities come from their Euler poles (v = omega x r, the phase's constant rotations): the part across the boundary says whether they close or open, the part along it marks a transform. The crust a few hundred km to each side then names the kind:

```
closing   continent | continent  -> collision
          ocean | continent      -> subduction, the ocean going under
          ocean | ocean          -> island arc, the older floor going under
opening   continent on either side -> rift; ocean only -> ridge
sliding   -> transform
```

Since the rotations are constant, a boundary point has closed at the same rate all phase long: shortening = closing rate x duration (mm/yr x Myr = km).

Constants:

- `SPACING`: Degrees between boundary samples.
- `SIDE`: Degrees to each side of a boundary at which its crust is looked up.
- `STILL`: mm/yr below which a boundary is not moving at all.
- `DOMINANT`: A boundary closes or opens when that part of the motion is at least this share of the sliding part; otherwise it is a transform.
- `KIND_WINDOW`: Samples to each side over which a boundary's kind, and its shortening, are smoothed along it. Near a threshold the kind flickered from sample to sample (dashed trenches), and shortening jumping between neighbours cut straight steps into the ranges.

Functions:

- `angular_velocities()`: {plate_id: omega, rad/Myr as an xyz vector}.
- `local_velocity()`: (east, north) velocity in km/Myr, i.e. mm/yr, of a point on a plate.
- `classify()`: Every boundary sample of the phase's present. age_at(lon, lat) gives the seafloor age there, to tell which ocean floor is older.
- `smoothed()`: The samples of one boundary line, in order, each taking the commonest kind among its neighbours (with the overriding side of the nearest neighbour of that kind), the side most of its neighbours' normals point to, and the mean shortening around it. Near-equal seafloor ages on both sides of an arc flipped its side from sample to sample, drawing the trench as bars across the boundary.
- `along()`: (point, unit tangent in east/north) every SPACING degrees of a line.
- `sample()`: (lon, lat, normal from a into b, closing and sliding mm/yr).
- `offset()`: The point `degrees` of arc away along an (east, north) direction.
- `describe()`: Name the boundary and turn its normal towards the overriding side (for a collision, a ridge or a transform the side does not matter).
- `write()`: The samples as GeoJSON points, to look at in QGIS.

### `climate.py`

A body's climate from its heights and planetary parameters: monthly temperature, precipitation and surface winds, and from them Köppen-Geiger classes (koppen.py). A worldbuilding model, fast enough to rerun after every change of the map, not a GCM.

```
temperature    a seasonal energy balance model on the lon/lat grid:
               C dT/dt = Q (1 - albedo) - e sigma T^4 + div(D grad T),
               after Budyko 1969 and Sellers 1969 in the two-dimensional,
               seasonal form of North, Cahalan & Coakley 1981,
               https://doi.org/10.1029/RG019i001p00091. e is the body's
               effective emissivity (shamash's greenhouse_effect), so the
               global mean follows the same balance as the body's own
               surface temperature; ice and snow brighten the albedo but
               its global mean is held at the body's Bond albedo.
circulation    the Hadley cell's width from Held & Hou 1980,
               https://doi.org/10.1175/1520-0469(1980)037%3C0515:NASCIA%3E2.0.CO;2,
               anchored to Earth's 30 deg; cells alternate thermally
               direct and indirect to the pole, and follow the ITCZ, the
               warmest latitude of each month and longitude.
ocean          the mixed layer carried by wind-driven gyres and cooled
               where coastal upwelling brings deep water up (ocean.py).
precipitation  wet at the ITCZ and along the storm tracks of the
               thermally indirect cells, dry where the air descends, more in warm air
               (Clausius-Clapeyron), less the further the air has come
               over land and the more it has climbed (a semi-Lagrangian
               sweep upwind), more on windward slopes.
```

Every coefficient marked heuristic is a guess calibrated on Earth.

Constants:

- `EARTH_PRESSURE`: Earth, the anchor of every scaling here.
- `EARTH_DIFFUSION`: W/m2/K, the heat transport of Earth's atmosphere and ocean as diffusion of dry static energy on the unit sphere (moist transport multiplies it), calibrated on Earth's zonal mean temperatures (heuristic).
- `LOCKED_DIFFUSION`, `LOCKED_RAIN_WIDTH`, `LOCKED_START`, `LOCKED_MAX_ORBITS`, `STEADY_YEAR`, `LONGEST_STEP`: the locked planets' transport, rain width, start, orbit budget, first year and longest step, see *Locked planets, dry worlds*.
- `TUNING`: The six constants that are a choice about the world rather than physics, settable per body through shamash-core's map.yml and shamash-gui, and recorded in climate.json; see *Climate tuning as settings* above.
- `LATENT_HEAT`: Moist transport (Hwang & Frierson 2010, https://doi.org/10.1029/2010GL045440): diffusing moist static energy c_p T + L q rather than c_p T multiplies D by 1 + (L / c_p) RH dq_s/dT, with q at the `humidity` setting's relative humidity over a body with an ocean. Zonal mixing is weaker than meridional by ZONAL_SHARE, or continents could not keep seasons of their own (heuristic).
- `EARTH_GRADIENT`: Earth's equator-to-pole difference of the model's sea-level temperature over its global mean, the Held & Hou scaling's reference: what gives Earth its 30 deg.
- `WATER_VAPOUR_FEEDBACK`: Outgoing radiation is linearised about the body's equilibrium temperature T0, e sigma T0^4 + B (T - T0), as in Budyko's A + B T, so the global mean is the body's own: B is the blackbody slope 4 e sigma T0^3 times this share on a body with an ocean, where warmer air holds more water vapour, a greenhouse gas (Earth: 0.62 x 3.35 = North et al.'s 2.09 W/m2/K). Without an ocean the exact law holds, see `radiated()`.
- `WATER_HEAT_CAPACITY`: J/m3/K of water, times the `mixed_layer` setting's metres; and `LAND_AIR_SHARE`, the share of the air column's heat capacity that takes part in the seasonal cycle over land (heuristic; Siberia's seasons hardly depend on it).
- `ICE_ALBEDO`: Albedo of ice and snow, on land by `frozen()` and at sea by `ice_cover()`; `LAND_ICE` the temperatures (deg C) over which ground goes from open to frozen (heuristic).
- `SEA_FREEZING`: K, the sea's freezing point and the zero of its enthalpy; `ICE_CONDUCTIVITY` W/m/K, `ICE_LATENT_HEAT` J/m3, `OCEAN_UNDER_ICE_FLUX` W/m2 (Wagner & Eisenman 2015's values); `ICE_THINNEST` m, the thinnest ice conduction is computed for; `ICE_CLOSING` m, the thickness at which a cell's cover is complete (see *Sea ice*).
- `LAPSE_SHARE`: The environmental lapse rate as a share of the dry adiabat g / c_p: Earth's 6.5 K/km of 9.8.
- `CONVERGED`: The spin-up ends when the cells' orbit means move less than this (K) on average, weighted by area.
- `ITCZ_SMOOTHING`: The width (deg of longitude) the temperature is smoothed over before the ITCZ is found; how far the ITCZ may stray is the `itcz_reach` setting.
- `SURFACE_WIND`: Surface winds: speed at the middle of a cell (m/s) and the angle they cross the isobars at, towards low pressure (heuristic).
- `BELT_BASE`: Precipitation is the `rainfall` setting (mm per Earth day) times the belt, moisture and inland factors; the belt's floor, ITCZ peak and width, and the storm tracks' peak and width, are these (heuristic, calibrated on Earth's ~1000 mm a year).
- `CLIMB_LOSS`: Moisture lost per km climbed, and `WINDWARD_GAIN`, the extra rain per unit of windward slope (heuristic); the km over which air loses its moisture over land is the `inland_scale` setting.
- `GYRE_DEPTH`: The mixed layer is carried by the wind-driven currents (ocean.py): their transport spread over a wind-driven layer GYRE_DEPTH deep (heuristic). Where the wind drives the surface water offshore, water from below wells up at UPWELLING_RATE times the Ekman transport per mixed layer (heuristic), at the temperature of the sea poleward of DEEP_WATER_LATITUDE, where deep water forms. Departure points are traced in substeps of at most ADVECTION_STEP_CELLS grid cells.
- `ARROW_SPACING`: Wind arrows written every this many degrees.

Functions:

- `build()`: The climate of a body written into out; returns the summary, which records the `settings` it ran with. heights is any whole-globe lon/lat array of metres (rows north first); planet is the mapping shamash-core writes to climate/planet.json; settings overrides `TUNING` key by key, and keys it does not name keep their default.
- `regrid()`: (land share, mean height of the land part) of each grid cell, from a finer whole-globe array, every fine cell weighted by its area.
- `spin_up()`: The energy balance model run orbit after orbit to a repeating year: {"months": (12, rows, cols) sea-level temperature in K, "open_albedo", "orbits", "converged", "change"}; change is the area-weighted mean move of the cells' orbit means in the last orbit, K. cooling is the lapse-rate drop to the ground (K) that decides where it is frozen.
- `radiated()`: one implicit step of heat loss by e sigma T^4, by Newton's method, for bodies without an ocean.
- `facing()`: the cosine of each cell's distance from the point under the star, negative on the night side; `mean_star_point()` its mean place over the year.
- `towards_star()`: `circulate()` for a locked planet: winds to that point and {"away": each cell's distance from it in deg, "inflow"}.
- `rain_belt()`: the belt factor of `precipitation()`, by ITCZ and storm tracks or by `away`.
- `departure()`: (lon, lat) each cell centre's air or water was at dt seconds ago, traced backwards along a velocity field (2, rows, cols), (east, north) in m/s, in substeps of at most ADVECTION_STEP_CELLS cells.
- `drifted()`: t with `share` of each sea cell replaced by the sea's value at its departure point (semi-Lagrangian advection, `at_departure` an interpolator; land is left out of the interpolation, and a cell whose departure point is mostly land keeps its own), then fixed to the heat content it had (`conserved`).
- `upwelled()`: t relaxed by `fraction` (per step) towards the deep water's temperature where water wells up, the heat it takes spread back over the globe, as the upwelled water warms again elsewhere (`conserved`).
- `conserved()`: moved shifted uniformly so its weighted heat content is before's: neither semi-Lagrangian advection nor upwelling conserves it alone (a global fixer).
- `frozen()`: Share of each land cell under ice or snow, from its temperature in K.
- `ice_cover()`: Share of each sea cell under ice, 0..1, from its enthalpy; it blends heat capacity and albedo.
- `sea_ice()`: one step of the enthalpy state: (temperature, enthalpy), open water held at freezing once its enthalpy goes negative, ice conducting and melting from below, thawed ice back to open water.
- `sea_ice_extent()`: M km2 of sea with any ice, most and least over the months, per hemisphere, and the thickest ice in m.
- `diffusion()`: Two implicit solvers, across latitude and along longitude, for (inertia - div(D grad)) T = rhs: each a tridiagonal system per column or row, factored once per orbit (Thomas algorithm), the longitudinal one cyclic (Sherman-Morrison). D scales Earth's transport by pressure, heat capacity, molar mass and rotation as in Williams & Kasting 1997, https://doi.org/10.1006/icar.1997.5759, and grows with the moisture warm air carries (`moist`), at the temperature (K) of the last orbit.
- `moist()`: 1 + (L / c_p) RH dq_s/dT of each cell, from the saturation vapour pressure by the Magnus formula (Alduchov & Eskridge 1996, https://doi.org/10.1175/1520-0450(1996)035%3C0601:IMFAOS%3E2.0.CO;2); 1 on a body without an ocean.
- `factored()`: A solver for tridiagonal systems along axis 0, one per column: the Thomas algorithm's forward sweep done once, its substitution per call.
- `cyclic()`: factored() for cyclic systems (row 0 and n-1 coupled, as longitude wraps), by Sherman-Morrison: one ordinary solve plus a correction.
- `circulate()`: Surface winds (12, 2, rows, cols), (east, north) in m/s, and {"hadley": deg, "edges": each cell's poleward edge in the coordinate stretched from the ITCZ (0) to the pole (90), "itcz": (12, cols), "storms": per month (latitudes (1, cols), side 1 north or -1 south, width in deg, tail: the share of the width it fades over towards the pole) of the storm tracks, the middle of each thermally indirect cell, "inflow": the winds precipitation() carries moisture along}.
- `convergence_line()`: (12, cols): the ITCZ, the temperature-weighted mean latitude of the warmest air within `itcz_reach` of the Hadley cell, after smoothing the temperature over ITCZ_SMOOTHING of longitude.
- `precipitation()`: (12, rows, cols) mm per Earth day.
- `carried()`: (humidity 0..1, windward slope) of each cell: air is saturated over the sea and loses moisture with every km it travels over land and every km it climbs, traced upwind by a semi-Lagrangian sweep.
- `interpolator()`: sample() at fixed lon/lat points, its indices and weights worked out once as a sparse matrix: a function of the field alone.
- `write_months()`: `monthly.npz`, the twelve months on the climate grid: temperature (deg C, at the ground), precipitation (mm/day), the grid's heights, the lapse rate, the solar longitude of each month's middle and the year in seconds; the first month starts at the March equinox.
- `months_at()`: Those months at one lon/lat: the temperature taken to sea level, interpolated and lowered to the given height, rain in mm per twelfth of an Earth year, and the Köppen class.
- `sample()`: Bilinear values of a whole-globe grid at lon/lat points, wrapping in longitude.
- `downscaled_classes()`: Köppen classes per DEM cell (see *Köppen per DEM cell*), in chunks of `DOWNSCALE_ROWS` rows.
- `arrows()`: Arrows of a velocity field (2, rows, cols) every ARROW_SPACING degrees, as GeoJSON lines from each point a third of the spacing per `typical` m/s downstream, or, compressed, with the square root of that length and at most 0.9 of the spacing, so slow flow stays visible beside fast; still points are left out.

### `cli.py`

`orogen VERB PHASE OUT`: one verb per algorithm, each reading a shamash-core tectonics phase directory and writing ESRI ASCII grids into OUT; `orogen reconstruct PHASE` writes the phase's own snapshots instead, so takes no OUT, and `orogen climate DEM OUT --planet planet.json` reads a dem.png instead (and takes a repeatable `--set key=value` for `TUNING`, refusing a key it does not know), as `hydrology`, `erosion` (`--aoi area.geojson` limits it to the polygons there), `deserts`, `settlements` (`--input networks/input.json`: settings, fixed cities, river and lake paths) and `networks` (the same input, and the cities.geojson settlements wrote into OUT) do, and `orogen lights NETWORKS_DIR --planet planet.json --map-width W` writes night.png there, with the climate's planet.json.

### `dem.py`

One global DEM of a phase's present, composed from the other algorithms:

```
base     continents rise from lowlands at the coast to an interior
         plateau; the sea floor falls from the coast over a shelf and a
         slope to its age-depth (seafloor.py)
detail   fractal noise on the sphere (noise.py) on the base
roots    land lifted by crust thicker than normal (crust.py, Airy)
ranges   grown for 20 Myr against the boundaries' uplift and the crust's
         recent thickening (orogeny.py, growth.py, crust.py)
cuts     the trenches, rifts and transforms (orogeny.py)
```

Uplift, depressions and detail scale with Earth's gravity over the body's: the same crust stands higher where it weighs less. That is a first-order guess, not isostasy; the base and the sea floor are left as on Earth. The result is clipped to the elevation range the map project uses.

Constants:

- `COAST_HEIGHT`: m: continental lowland at the coast, and the interior it rises to.
- `INTERIOR_SCALE`: km over which the land rises (e-folding).
- `SHELF_DEPTH`: m, the shelf break; `PASSIVE_SHELF_WIDTH` and `ACTIVE_SHELF_WIDTH` km to it on passive and active margins (Harris et al. 2014's means, since 2026-11-10; one `SHELF_WIDTH` of 100 km before); `ACTIVE_KINDS` the boundary kinds that make a margin active; `ACTIVE_REACH` km from an active boundary sample within which the shelf is active, ramping to passive at twice it (heuristic); `SLOPE_WIDTH` km of slope from the break down to the ocean floor.
- `COAST_REACH`: km beyond which the coast no longer shapes the ground: the rise inland has e-folded five times over, shelf and slope end by 288 km.
- `ROUGHNESS`: m, standard deviation of the plain noise on the base (scaled by gravity), which also seeds the drainage the ranges grow from. The ridged mountain noise (`MOUNTAIN_ROUGHNESS`) went with the profiles on 2026-12-08.
- `COAST_OCTAVES`, `COAST_FREQUENCY`: the coast warp's noise.
- `VOLCANOES`: the cones' file name beside dem.png.
- `UPLAND_HEIGHT`, `UPLAND_FREQUENCY`, `UPLAND_NOISE_SHARE`, `UPLAND_SHIFT`, `UPLAND_FLOOR`: m of the highest uplands on Earth, the noise frequency, the noise's share against the convection potential, a shift added before clipping to 0..1, and the share added to the floor. `SAG_DEPTH`, `SAG_FROM`, `SAG_FULL`: m of the deepest sag and the field values where sagging starts and is full (see *Inland basins*).

Functions:

- `displaced()`: every cell centre moved by two noise fields, `amplitude` degrees per standard deviation (see *Coast and lakes*); `warped()`: the land raster at those points; `moved()`: a field sampled there (see *Boundaries warped with the coast*).
- `uplands()`: m of dynamic topography per cell, negative in sags (see *Mountain ranges refined*, *Inland basins*).
- `thickened()`: 0..1 per cell, crust from `crust.FLOW_FROM` to `FLOW_FULL` km; `interior_ranges()`, `INTERIOR_RANGE_RATE`, `INTERIOR_RANGE_FREQUENCY`: the uplift of low ranges on thick crust; the coast rise fades with `thickened` (see *Plateau interiors*).
- `volcano_heights()`: the cones Terrain wrote beside a dem.png, or None.
- `compose()` returns (heights, the cones in them).
- `coast_distance()`: km from each cell to the nearest shore cell (land beside sea) of the land raster; infinite beyond COAST_REACH.
- `shelf_width()`: km of shelf per cell, `ACTIVE_SHELF_WIDTH` within `ACTIVE_REACH` of a subduction, arc or collision sample, `PASSIVE_SHELF_WIDTH` beyond twice it, linear between. `compose` classifies the boundaries before the base for it.
- `build()`: compose() written into out: dem.png (16-bit, `elevation` (low, high) spanning black to white), dem_8bit.png, relief.png, dem.json and, with asc, the float grid dem.asc. Returns the heights. With an `area`, blended into the DEM already in out (see *Areas*). With `continents` (polygons in GeoJSON coordinate form, shamash-core's drawn continents; `--continents FILE` on the CLI), they are the land instead of the phase's continents at 0 Ma: compose builds the land once and hands it to `seafloor.age` and `boundaries.classify` (both take `land=`, defaulting to the 0 Ma continents), while the boundaries stay the phase's plates (2026-10-22).
- `previous()`: the heights and 8-bit greys of the DEM in out, refused when there is none or it has another resolution or elevation range.

### `grid.py`

A whole-globe grid in longitude and latitude, the one thing every algorithm here shares: cell centres, polygons rasterised onto it, and the ESRI ASCII grid it is written out as (GDAL and QGIS read it as is).

Row 0 is the northernmost, column 0 starts at -180 deg, as in an equirectangular map image.

Functions:

- `centres()`: (lon, lat) of every cell centre, each an array of shape (height, width).
- `threaded()`: a function over slices of an array in threads, results in order (see *Threads for noise and nearest lookups*); `WORKERS`.
- `rasterise()`: Whether each cell centre lies inside the geometry.
- `at()`: The value of the cell holding (lon, lat).
- `nearest()`: For every cell, the nearest of a set of points: (cell indices into the flattened grid, point indices, km on the sphere), cells beyond reach_km left out. Both on the unit sphere, with `nearest_index()`.
- `write_png16()`: values as a 16-bit greyscale PNG, low as black and high as white.
- `write_png8()`: `png8_grey()` written by `write_grey8()`: values as an 8-bit greyscale PNG, low as black and high as white, rounded away from sea level: up above 0 m, down at or below, so no land turns to sea or sea to land. The 8-bit form a drawing program reproduces exactly; Inkscape rounds a 16-bit one with a bias.
- `write()`: values as an ESRI ASCII grid, NaN as NODATA, with the CRS beside it in a .prj when given.
- `read_png16_at()`: One cell's value of a PNG written with write_png16.
- `read_png16()`: The values a Grid wrote with write_png16, black as low and white as high. Only 16-bit grey is read.
- `read_png_rows()`: the raw bytes of a PNG of one bit depth and colour type, read through Pillow (`PNG_MODES`), refusing any other; `read_png8()` and `read_rgba()` are it for 8-bit grey and RGBA.
- `AREA_TAPER`: km (at the equator) over which an area ramps from nothing at its edge to everything inside (erosion, terrain).
- `area_weight()`: 0..1 per cell of an area (polygons in GeoJSON coordinate form), exactly 0 everywhere outside it, 1 from `AREA_TAPER` inside its edge.
- `area_shape()`: the union of such polygons as one shapely geometry.
- `equal_area_km2()`: km2 of a lon/lat geometry on a sphere of radius m, through Lambert's cylindrical equal-area projection.
- `on_one_side()`: (feature, cut) for every GeoJSON feature inside (or outside) a shape: untouched when wholly on that side (touching the border counts as outside), cut when across it, left out otherwise.
- `previous_features()`: the features of a GeoJSON file, none when it does not exist.
- `great_circle()`: km between points, by the haversine formula.
- `cell_areas()`: m2 of a cell in each row on a sphere of the radius, as a column to broadcast; they sum to 4 pi r^2.
- `cell_boxes()`: shapely boxes of the cells at flat indices, every edge computed from integer indices so neighbours share theirs exactly and `coverage_union_all` joins them.
- `box_mean()`: one box-filter pass, `half` cells to each side, wrapping in longitude and held at the poles; `orogeny.blurred` is two of them.
- `neighbour()`: flat index of every cell's neighbour one step (dr, dc) away, wrapping in longitude and crossing a pole into the column half way round; only of `cells` when given.
- `ringed()`: the values with those neighbours as one more row and column on every side.
- `step_length()`: length of that step per row in cells, the east-west part shortened by cos(latitude).
- `write_png()`, `write_rgba()`: a PNG of grey, 16-bit grey or RGBA, filtered and compressed by Pillow; RGBA from (rows, cols, 4) bytes.
- `read_asc()`: (values with NODATA as NaN, cell size) of an ESRI ASCII grid.

### `depressions.py`

Depression filling and labelling by Priority-Flood+epsilon (Barnes, Lehman & Mulla 2014, https://doi.org/10.1016/j.cageo.2013.04.024), with the plain queue of their improved variant for the cells it raises. Only cells below the lowest pass on their way to the sea and the rims around them are visited, found over the graph of basins (Cordonnier, Bovy & Braun 2019, https://doi.org/10.5194/esurf-7-549-2019; see *The same maps, faster*).

Constants:

- `EPSILON`: m added to every raised cell over the one that flooded it, so a filled depression still drains to its spill point.
- `OFFSETS`: the eight (row, column) neighbour steps, shared with drainage.py.

Functions:

- `coast()`: indices of sea cells with a land neighbour (used by suitability.py).
- `steepest_descent()`: each land cell's lowest neighbour, itself in a pit. Here `heights` are the land cells' with the sea as one last entry at −inf, and `near` the eight neighbours of each land cell in that numbering.
- `basins()`: (basin number per cell, how many), the sea's the last one.
- `basin_passes()`: the sparse graph of the passes between touching basins, each edge the height to cross at one pair of cells.
- `lowest_passes()`: per basin the highest pass on the best way to the sea, −inf for the sea.
- `below_passes()`: whether the flood raises each cell.
- `flood()`: (filled heights, depression label per cell, -1 where not raised, spill cell per depression). A depression is everything flooded from one spill point, so nested ones count as one. Refuses land that is not exactly the cells above 0 m.

### `drainage.py`

Flow routing on the filled surface.

Functions:

- `receivers()`: D8 (O'Callaghan & Mark 1984, https://doi.org/10.1016/S0734-189X(84)80011-0): each land cell drains to its steepest of eight neighbours, east-west steps shortened by cos(latitude). Sea cells are their own receivers (roots).
- `levels()`: cells grouped by hops from their root, level 0 the roots: a breadth-first search up the donor lists, one numpy step per level.
- `accumulate()`: a per-cell quantity summed downstream, level by level; `passes` (0..1 per cell) is the share each cell hands on, 0 for a terminal lake.
- `accumulate_clamped()`: the same, never below 0: a glacier that has melted carries nothing on.
- With a random generator, `receivers()` is Rho8 (Fairfield & Leymarie 1991, https://doi.org/10.1029/90WR02658): a diagonal step's length times (2 - r)/sqrt(2), r uniform in [0, 1), as WhiteboxTools implements it; hydrology keeps plain D8.

### `runoff.py`

Runoff from the climate's coarse grids on the fine DEM.

Constants:

- `FU_OMEGA`: 2.6, the parameter of Fu's curve that reproduces Budyko's.
- `HOT_MONTH`, `HOT_MONTH_PET`: from 26.5 C a month evaporates 135 mm, where Thornthwaite's nomogram lines all meet; his table rises somewhat above it, so hot climates are a little wet here.
- `EARTH_YEAR_DAYS`: precipitation and PET are per Earth year, as climate.py writes them.

Functions:

- `coarse_index()`: the coarse cell of every fine cell, as climate.regrid maps them.
- `monthly_temperatures()`: (12, cells) of the cosine year between the coldest and warmest month, shared by PET and cultivability.
- `downscaled()`: the climate's mean, warmest and coldest temperature and precipitation on the fine grid, temperatures corrected by the lapse rate (LAPSE_SHARE g / c_p) from the land height the climate model used (climate.regrid) to the fine cell's own.
- `potential_evaporation()`: Thornthwaite 1948 (Geographical Review 38:55-94; DOI not verified), mm per Earth year, over a 12-month cosine year between the coldest and warmest month, 30-day months of 12-hour days.
- `evaporation()`: actual evaporation by Fu's form of the Budyko curve, E = P (1 + phi - (1 + phi^w)^(1/w)), phi = PET / P (Fu 1981; Zhang et al. 2004, https://doi.org/10.1029/2003WR002710).

### `lakes.py`

A water balance for every depression: Fill-Spill-Merge (Barnes, Callaghan & Wickert 2021, https://doi.org/10.5194/esurf-9-105-2021) on one level, without merging nested depressions separately. All depressions start spilling, their bed (fill of `MIN_LAKE_DEPTH` or more) evaporating as open water (P - PET); any whose outflow is not positive turns terminal and hands nothing on; repeat until no more turn (the set only grows). A terminal lake then fills from its lowest cell up until its net evaporation equals its inflow.

Constants:

- `MIN_LAKE_DEPTH`: m of fill below which a raised cell is a flat, not lake bed.
- `MIN_LAKE_CELLS`: smaller lakes and salt flats are left out (noise pits).
- `SALT_FLAT_SHARE`: a terminal depression too dry for a lake of MIN_LAKE_CELLS is a salt flat over its deepest share of fill depth (heuristic).
- `NONE`, `LAKE`, `TERMINAL`, `SALT_FLAT`, `KINDS`: cell kinds and their names.

Functions:

- `balance()`: {"kind" per cell, "flow" per cell (m3 a year, terminal lakes swallowing theirs), "terminal" and "level" (m) per depression, "inflow" per depression}.

### `rivers.py`

Functions:

- `strahler()`: stream order (Strahler 1957, https://doi.org/10.1029/TR038i006p00913) of every channel cell, level by level from the sources.
- `segments()`: (lon, lat, order, discharge) per stretch between a source or confluence and the next confluence, the sea or a lake, ending on the cell it joins so lines meet.
- `parts()`: a polyline split where it jumps across the antimeridian or a pole. At the antimeridian both sides get the crossing point at ±180° (0.4.10-rc.7, answer 455a), otherwise the cells next to it stay without a line and boats cannot pass; a jump along one latitude above `POLE_LATITUDE` (85°) that leaves `POLE_GAP` (90°) or more open is `Grid.neighbour`'s step over a pole and stays open. The gap alone is no sign of it: `networks.straightened` makes sea lanes with legs up to 180° long. Built Hydrology and Networks layers get it when rebuilt; **then the same seed gives other city sites, roads and lights wherever a river crosses the date line**, since `settlements.drawn` picks every city from the weights of all cells.
- `geojson()`: segments as GeoJSON with `order` and `discharge` (m3/s).

### `hydrology.py`

Constants:

- `WATER_RGB`: colour of water.png's water (only its alpha is read downstream).
- `RIVER_RADIUS`, `WIDEST_RIVER`: px radius of a river at the threshold discharge on a 10000 px map (`REFERENCE_WIDTH`), growing with its fourth root, and the cap.

Functions:

- `water_balance()`: per cell runoff (mm), land runoff, open-water balance and evaporative demand (m3 a year).
- `build()`: everything written into out: rivers.geojson, lakes.geojson (kind, level m, area km2), runoff_mm.asc on the climate's grid, water.png (RGBA, lakes and rivers, at the map's width) and hydrology.json; returns the summary with timings. With an `area`, `kept_outside` merges them with the earlier run in out.
- `endorheic_share()`: share of land area (0..1, 3 figures) whose flow ends in a terminal depression rather than the sea: the cells of terminal depressions, flagged by `label`, carry the flag up every flow path level by level; in hydrology.json since 2026-11-05, always global, also with an `area`. Computed before `build` reuses the name `found` for its outputs. The sample Earth gives 0.100 and every other output stayed byte-identical (hashed); an island cone gives 0 and the same cone with a terminal crater 0.079, its crater's 0.071 of the area plus the slopes draining in.
- `kept_outside()`: the new rivers, lakes, water image and runoff inside the area and the earlier run's outside it (see *Areas*).
- `lake_features()`: one polygon per lake, a union of its `Grid.cell_boxes` (only those cells are boxed: all 6.5 M at 0.1 deg would not fit).
- `coarse_runoff()`: (the climate's grid, the area-weighted mean runoff over the land of each of its cells); it was `write_coarse_runoff`, split so an area can merge it before it is written.
- `water_image()`, `stamp()`: lakes by nearest cell, rivers as discs every half pixel along each segment.

### `erosion.py`

Constants:

- `FLUVIAL_ERODIBILITY`: K, 1/yr for A in m2 and m 0.5, calibrated on ea at 0.1 deg; map.yml's `erodibility` multiplies it.
- `AREA_EXPONENT`: m 0.5 (n is 1, which the implicit solver needs).
- `GLACIER_BAND`: m from the equilibrium line to where all precipitation turns to ice (Hergarten's example band).
- `HILLSLOPE_DIFFUSIVITY`: m2/yr, the sub-grid smoothing; see above.
- `ITERATIONS`: Gauss-Seidel passes per step.
- `LOWEST_LAND`: m land is held at, so it never becomes sea.
- `DESERT_DRYNESS`: dryness per Köppen class name; `desert_dryness()` maps Climate's classes onto the DEM, `spilled()` the share of its water each cell hands on, less where it leaves a dry basin (see *Inland basins*).

Functions:

- `receiver_distance()`: m from each cell to its receiver, on the sphere; 0 where it is its own.
- `hillslope()`: linear diffusion, implicit across latitude then cyclic along longitude, with climate.py's `factored` and `cyclic`; the sea held at 0 m.
- `step()`: one time step: flood, Rho8 receivers, discharge and ice flux as areas (A_w: runoff over the body's mean; A_i: ice production p min(-T_warmest / (lapse GLACIER_BAND), 1) accumulated with `drainage.accumulate_clamped`), the Gauss-Seidel solve, lake deposition, diffusion. Returns the heights, sediment exported, lake overflow, the last pass's largest move and the glaciated share.
- `erode()`: `steps` steps over `duration` Myr, each step's change weighted by `Grid.area_weight` when an `aoi` is given; returns the heights and the mass balance (km3) with the deepest incision and thickest deposit (with an aoi: no exported or overflow volumes, and `aoi_share_of_land`).
- `build()`: erode() written into out (with `young` cones taken off first and added back after; see *Mountain ranges refined*): dem.png, dem_8bit.png, relief.png, dem.json, change.png (16-bit, -reach..reach m, both written in erosion.json) and erosion.json.

### `deserts.py`

Constants:

- `ARID_CLASSES`: the Köppen classes a sand sea may lie in, found by name in koppen.json.
- `ERG_SLOPE`: m/km, the steepest smoothed slope of a sand sea.
- `SLOPE_REACH`: km, half the width of the box the slope and the local mean height are smoothed over.
- `BASIN_REACH`: km, half the width of the box of the regional mean height a sand sea must lie below.
- `MAJORITY_REACH`: km, half the width of the majority filter over the mask.
- `MIN_ERG_KM2`: smaller sand seas are left out.
- `TRANSVERSE_SHARE`, `LINEAR_SHARE`: RDP/DP above which dunes are transverse, and from which linear; below, star.
- `SEASONS`: the climate's wind files read.
- `CREST_SPACING`: degrees between drawn crests (and star dunes).
- `STAR_SIZE`: degrees of each arm of a drawn star dune.

Functions:

- `arid()`: land in `ARID_CLASSES`, the climate's grid mapped onto the DEM's.
- `cells()`: km as whole cells at the equator, at least 1.
- `sandy()`: the arid cells that make a sand sea.
- `outlines()`: (polygon, km2) per connected sand sea of at least `MIN_ERG_KM2`.
- `drift()`: (arrow starts, transport vectors east/north proportional to speed^3) of both seasons.
- `winds_over()`: the vectors of the arrows inside a sand sea, else of the nearest arrow point.
- `regime()`: (RDP/DP, crest trend 0..179 deg, dune type) of a set of vectors.
- `crests()`: lines along the trend every `CREST_SPACING`, or small crosses for star dunes, clipped to the sand sea, as a MultiLineString; the trend is drawn in the lon/lat plane, stretched by 1/cos(latitude) so it reads true on an equirectangular map.
- `build()`: ergs.geojson (`erg`, `dune_type`, `crest_azimuth`, `rdp_dp`, `area_km2`), crests.geojson and deserts.json into out; returns the summary. With an `area`, `kept_outside` merges them with the earlier run in out.
- `kept_outside()`: the new ergs and crests inside the area, numbered after the highest kept, and the earlier run's outside it.

### `suitability.py`

Constants:

- `FACTORS`: the factor names a recipe may weigh.
- `FLOOR`: added to every factor before its weight is applied, so a factor of 0 costs at most FLOOR^w.
- `GROWING_BASE`, `GROWING_DAYS`, `MOISTURE`, `DAYS_PER_MONTH`: deg C above which degree days count, the degree days and AET/PET over which cultivability ramps from 0 to 1 (ours, heuristic).
- `STEEP_SLOPE`: m/km at which `steep` reaches 1; `SLOPE_REACH`: km of slope smoothing.
- `WATER_REACH`, `CITY_REACH`: km e-folding of the proximity factors (`city` is for M6c's objects).
- `GREAT_RIVER`, `SMALL_RIVER`: m3/s between which a river's pull grows (log), from a quarter to all of it.
- `LAKE_KINDS`: lake kinds that count as water (salt flats do not).

Functions:

- `coarsened()`: the DEM on a coarser grid, land where at least half the area is land.
- `cultivable()`: 0..1 per cell from the downscaled climate.
- `ramp()`: values mapped linearly from low..high to 0..1, clipped.
- `proximity()`: e^(-d/reach) to the nearest of a set of points, 0 beyond 3 reaches, optionally weighted per point.
- `river_points()`, `lake_shapes()`: hydrology's rivers.geojson as points at most one cell apart, with discharge, lakes.geojson's lakes.
- `river_size()`: 0.25..1 per river vertex by discharge.
- `lake_mask()`, `river_discharge()`: lake cells (STRtree query of cell centres), and the largest discharge per cell, shared with networks.
- `factors()`: every factor in 0..1 per cell, plus `habitable` (land, not lake, warmest month above 0 C) and `lake_water`.
- `score()`: prod (FLOOR + f)^w over a recipe, 0 where not habitable; refuses unknown factors.

### `settlements.py`

Constants:

- `NETWORK_RESOLUTION`: degrees of the grid cities (and M6b's roads) live on.
- `CITY_RECIPE`: the factor weights for cities, calibrated on Earth (above).
- `MARKET_EXPONENT`: market radius proportional to population to this power.
- `CONCENTRATION`: placement probability proportional to score to this power.
- `PORT_PROXIMITY`: coast or lake factor from which a city is a port (about 28 km).

Functions:

- `zipf()`: populations P1 / r^a for ranks 1..count.
- `ranked()`: fixed cities paired with populations (their own, taking the nearest rank, else the largest remaining) and the remaining sizes.
- `market_radius()`: km a city keeps others out of.
- `exclude()`: zeroes the score within km of a point, on the sphere.
- `place()`: (cities largest first, how many found no room). `around`: cities already there, whose market radius is excluded first.
- `geojson()`: cities with name, population, rank, port, fixed.
- `drawn()`: one cell by weighted chance (score^`CONCENTRATION`), as (lon, lat), or None when nothing is left.
- `place_objects()`, `objects_geojson()`: objects of every recipe kind, and their GeoJSON (`kind`). `inside`: a cell mask outside which nothing is placed; `around`: objects already there, whose kind's spacing is excluded first.
- `outside()`: for an area, the cell mask inside it, the fixed cities to place, and the earlier run's cities and objects outside it; for none, nothing kept.
- `build()`: cities.geojson, objects.geojson, suitability.png (8-bit, the city score) and settlements.json (with placed objects per kind) into out. With an `area`, new cities and objects only inside it, the earlier ones outside kept.

### `networks.py`

Constants:

- `HEIGHT_SCALE`, `RELIEF_SCALE`: m; land cost x (1 + mean height / HEIGHT_SCALE) x (1 + sub-grid relief / RELIEF_SCALE) (calibrated by eye).
- `RIVER_SHARE`, `SEA_SHARE`: cost per km on a navigable river and on water, as a share of flat ground (heuristic).
- `HARBOUR_HOURS`, `HARBOUR_REACH`: the cost from a port to its harbour, and how many cells away the harbour may be.
- `GRAVITY_EXPONENT`: 2, on the travel cost between cities.
- `CLASS_SHARES`: the top shares of land edges by traffic that are highways and roads; the rest are tracks.
- `LANE_SHARE`: the top share of sea edges by traffic that are kept as lanes.
- `DETOUR`: how many times as long the way over the other roads may take before a road is kept.
- `SIMPLIFY`: degrees of Douglas-Peucker simplification of the drawn lines.

Functions:

- `hours_per_km()`: Tobler's walking time, averaged over both directions.
- `relief()`: the standard deviation of land heights inside each coarse cell.
- `terrain()`: heights, relief, land, water (sea and lakes, none without sea lanes), ice (warmest month at or below 0 C) and navigable river cells.
- `step_costs()`: per direction, the neighbour index and the cost of stepping there (inf where impassable or between land and water).
- `cell_of()`, `harbour()`, `seeds()`: the cell of a point, a port's nearest water cell, every city's starts.
- `flood()`: (cost, owning city, back-pointer) per cell.
- `borders()`, `traced()`, `edges()`: the cheapest crossing between each pair of touching regions, the path back to a city, the edges with their cells and kind (land, river, sea).
- `link()`, `reached()`: an edge entered both ways, and Dijkstra from one city, up to a limit: (hours per city, the edge each was reached by).
- `traffic()`: gravity flow per edge.
- `without_detours()`: the roads left after the greedy spanner.
- `classified()`, `in_sight()`, `straightened()`, `geojson()`: classes, line-of-sight straightening of lanes, roads.geojson.
- `build()`: roads.geojson and networks.json into out, reading cities.geojson there.

### `lights.py`

Constants:

- `LIGHT_RGB`: the colour of the lights (warm, sodium-like).
- `GLOW_KM`: km, the e-folding radius of the smallest and the largest city's glow.
- `DIMMEST`: peak alpha of the smallest city's glow; the largest reaches 1.
- `HIGHWAY_ALPHA`, `HIGHWAY_RADIUS`: alpha and px radius (on a 10 000 px map, `REFERENCE_WIDTH`) of lit highways.

Functions:

- `glow()`: a Gaussian added (by maximum) into the alpha array, wrapping in longitude.
- `image()`: the RGBA night image of cities and highways.
- `build()`: night.png into the networks directory from cities.geojson and roads.geojson there.

### `history.py`

Where a phase's plates overlapped and pulled apart, accumulated over its snapshots: on a fixed grid, the Myr each cell lay under two or more plates (convergence) and under none (divergence). Cells are places, not crust -- the crust moves on with its plate -- so this is a footprint of where the action was, the raw input for deciding where mountains rise.

Functions:

- `footprint()`: (overlap_myr, gap_myr) arrays over the grid.

### `koppen.py`

Köppen-Geiger climate classes from monthly temperature and precipitation.

The rules are Kottek et al. 2006, "World Map of the Köppen-Geiger climate classification updated", https://doi.org/10.1127/0941-2948/2006/0130, with two generalisations for other worlds: a "month" is a twelfth of the body's year, and summer is each cell's warmest six of them rather than a calendar half-year. Thresholds are in Earth months and years, so precipitation comes in mm per 30 days.

Classes are numbered and coloured as in Beck et al. 2018, https://doi.org/10.1038/sdata.2018.214, so a map can be compared with theirs code for code; their legend has no As (it is merged into Aw), so As is 31, in a colour of our own between Am and Aw.

Constants:

- `CLASSES`: (code, name, (r, g, b)), Beck et al. 2018's legend plus As.
- `DESCRIPTIONS`: name → a short English name for each class (2026-11-28, after Kottek et al. 2006 and Peel et al. 2007, https://doi.org/10.5194/hess-11-1633-2007); `climate.write` puts it into koppen.json as `description`, which the desktop's climate legend shows in its tooltips.

Functions:

- `classify()`: Class codes of every cell: temperature (12, ...) monthly means in deg C, precipitation (12, ...) in mm per 30 days.
- `coarsened()`: classes onto a coarser grid of (height, width) by area-weighted majority; NaN where less than half the cell is classified.

### `noise.py`

Seeded fractal noise on the sphere, for the detail no boundary profile draws. Evaluated at each cell's 3D unit vector rather than its lon/lat, so there is no seam at the antimeridian and no pinching at the poles.

The base is Perlin's improved gradient noise (Perlin 2002, "Improving Noise", https://doi.org/10.1145/566654.566636): gradients from the twelve edge directions of a cube, blended by the quintic fade 6t^5 - 15t^4 + 10t^3. A hash of the lattice point stands in for his permutation table, so any seed works without storing one. fbm sums octaves of doubling frequency and halving amplitude; ridged folds each octave at zero (1 - |n|), the sharp crests of mountain noise.

Constants:

- `CHUNK`: Cells evaluated at once, to keep the eight lattice corners in memory; 25 000 since 0.4.8 rc.1, each chunk in its own thread.

Functions:

- `mixed()`: the last rounds of a well-mixed unsigned hash; `PRIMES` the factors that turn a lattice point's three coordinates into its first.
- `perlin()`: Gradient noise, about -1..1, at points of shape (n, 3).
- `fbm()`: Octaves of noise summed and normalised: about -1..1, or 0..1 ridged.
- `on_sphere()`: fbm at every cell of the grid, through its 3D unit vector, scaled to mean 0 and standard deviation 1 over the globe: raw fbm spreads only about 0.15, and ridged noise centres near 0.64, not 0.5.

### `ocean.py`

Wind-driven ocean currents and coastal upwelling, from a body's surface winds, its sea and its rotation.

The wind's torque on the sea drives one gyre per basin between the trades and the westerlies, and because the Coriolis parameter grows with latitude (the beta effect) each gyre's return flow is squeezed against the western side of its basin: the Gulf Stream and the Kuroshio. Both follow from the Stommel model of the wind-driven circulation, Stommel 1948, https://doi.org/10.1029/TR029i002p00202, which is solved here for the transport streamfunction psi over the sea:

```
r laplacian(psi) + beta d(psi)/dx = curl(tau) / rho_water
```

with psi = 0 on land, tau the wind stress by bulk drag and r the bottom friction, set so the western boundary layer r / beta is BOUNDARY_CELLS grid cells wide, as the grid must resolve it. Along a coast where the wind drives the surface water offshore (Ekman transport, tau x k / (rho f)), cold water wells up from below: the Humboldt, Benguela and California coasts.

Known limits: no Antarctic Circumpolar Current (psi = 0 on both sides of a passage lets nothing through), no equatorial cold tongue (Ekman transport is singular at the equator), no thermohaline overturning, and the plane is the lon/lat grid with the sphere's metric terms left out.

Constants:

- `DRAG`: Bulk drag coefficient of wind on the sea surface.
- `BOUNDARY_CELLS`: Width of the western boundary current in grid cells.
- `ISLAND_CELLS`: Land patches of fewer cells than this count as sea for the currents, or every islet would be a wall the gyres must go around.
- `CURRENT_LATITUDES`: Currents are solved within this latitude; beyond it the meridians converge too fast for the plane approximation.
- `EKMAN_LATITUDE`: No Ekman upwelling this close to the equator, where f vanishes.
- `RELAXATION`: Over-relaxation factor and convergence of the SOR solve.

Functions:

- `currents()`: ((east, north) transport per unit width in m2/s, (2, rows, cols); the streamfunction psi in m3/s, rows x cols). wind is the annual mean surface wind (2, rows, cols) in m/s; start a previous psi to begin from; open_water open_sea(sea), when already worked out.
- `stress()`: Wind stress (2, rows, cols) in N/m2, by bulk drag on air of the body's surface pressure at 288 K.
- `curl()`: d(tau_north)/dx - d(tau_east)/dy, centred, rows north first.
- `open_sea()`: The sea with land patches under ISLAND_CELLS cells counted as sea.
- `upwelling()`: Offshore Ekman transport (m2/s) of every coastal sea cell, where the wind drives the surface water away from the coast; 0 elsewhere.

### `volcanoes.py`

Arc volcanoes and hotspots as cones on the DEM (see *Mountain ranges refined*, fourth round).

Constants: `FRONTS`, `ARC_SHARE`, `ARC_HEIGHT`, `HOTSPOTS`, `HOTSPOT_SPACING`, `HOTSPOT_SHARE`, `HOTSPOT_HEIGHT`, `SEAMOUNT_HEIGHT`, `RADIUS`, `RADIUS_CELLS`, `SMALLEST`, as described there.

Functions:

- `arc_vents()`, `hotspot_vents()`: (lon, lat, size) of each vent; arc sizes in m, hotspot sizes as shares.
- `cones()`: (arc cones in m, hotspot cones as shares) on the grid; `profile()` draws one set.
- `raised()`: m added to a surface: the arc cones plus each hotspot cone, its height by whether the surface there is land or sea, times Earth's gravity over the body's.
- `great_circle_km()`: km between a point and others.

### `orogeny.py`

What the plate boundaries do to the ground (see *Ranges grown from uplift*; the profiles before 2026-12-08 are in git history). Every cell takes, for each kind, its nearest boundary sample of that kind and its signed distance x (km, positive on the side the sample's normal points to: the overriding plate).

Constants:

- `REACH`: km beyond which no boundary is looked up.
- `BLUR`: km of box blur, twice over, on the depressions: where the nearest sample switches to another line, the profiles meet in a straight seam.
- `FASTEST_CLOSING`: mm/yr at which the uplift is full (Cortial's v0).
- `UPLIFTS`: per uplifting kind, (m/yr at full closing, km of the peak from the boundary, km of the falloff's half-width in front of the peak, behind it).
- `ISLAND_FREQUENCY`: frequency of the noise that breaks arcs into islands.
- `FOLD_WAVELENGTH`, `FOLD_CELLS`, `FOLD_AMPLITUDE`, `FOLD_WANDER`, `FOLD_FREQUENCY`, `FOLD_PATCH_FREQUENCY`: km between folds (at least `FOLD_CELLS` cells), their largest relative amplitude, the wander noise in wavelengths and its frequency, and the frequency of the noise that varies the amplitude from 0 to full; `SEGMENT_SPREAD`, `SEGMENT_FREQUENCY`: the along-strike variation, exp(spread × noise).

Functions:

- `uplift()`: m/yr per cell, the highest any kind gives.
- `falloff()`: (1 − ((x − peak)/width)²)², the front width before the peak and the back width behind it; `uplift` passes only the overriding side for subduction and arcs.
- `folds()`, `segments()`: the multipliers of *Mountain ranges refined*; `fold_wavelength()` and `fold_fields()` (the wander and patches noise) are found once for all kinds.
- `islands()`: the arcs' multiplier, 1.6 × max(noise, 0).
- `depression()`: metres, the deepest of the trench, rift and transform profiles, blurred.
- `trench()`, `rift()`, `transform()`: the profiles across x.
- `blurred()`: Two passes of a box blur BLUR km wide, east-west wrapping round the antimeridian, north-south held at the poles.
- `nearest()`: (signed distance km, shortening km) of each cell to its nearest sample, NaN beyond REACH; empty samples give all NaN.

### `crust.py`

The crust as samples riding on the plates (see *Crust*).

Constants:

- `STEP`: Myr between overlap checks (Cortial's 2).
- `NORMAL_THICKNESS`, `THICKEST`: km, the crust drawn continents start with and the most a collision stacks.
- `CRUST_DENSITY`, `MANTLE_DENSITY`: kg/m³ for Airy isostasy.
- `SPREAD_ROUNDS`: rounds of sharing crust beyond `THICKEST`, each a lattice spacing further; the last one reaches the whole plate.
- `THINNING`: Myr, the e-folding time of thick crust back to `NORMAL_THICKNESS` (25 since rc.6).
- `FLOW_FROM`, `FLOW_FULL`: km of crust from which it flows, and fully; `CHANNEL_THICKNESS` km, `CHANNEL_VISCOSITY` Pa s of the flowing lower crust; `GRAVITY`, `SECONDS_PER_MYR` for its diffusivity (see *Plateau interiors*).
- `LABEL_PASSES`: lattice steps over which uncovered ground finds the plate beside it.
- `FIELDS`: what `next/crust.npz` keeps per sample.

Functions:

- `simulate()`: the crust at 0 Ma after the phase, from the folded drawn plates, the drawn land and the poles; `progress(Myr done, Myr)` after each step.
- `start()`: the samples at the drawing: one per lattice cell, on the drawn plate there (0 if none), continental inside the drawn land; carried from `seed/crust.npz` by the nearest sample, the drawing deciding the crust type.
- `lattice_rings()`, `lattice_centres()`, `lattice_cell()`, `lattice_neighbours()`: the equal-area lattice: rows `resolution` apart, each with cells about `resolution` wide.
- `owners()`, `owned()`: per plate, which sample sits in each lattice cell of the plate's own frame; a live one or -1.
- `turn()`, `moved()`: a plate's rotation after a share of the phase, and the samples' positions on the globe.
- `flowed()`: thick crust evened out between neighbouring samples of a plate; `channel_diffusivity()` its K in km²/Myr (see *Plateau interiors*).
- `resolve_overlaps()`: each sample rotated into every other plate's frame; where it lands on that plate's live sample, `subducted()` picks who goes under, by `overriding()` (more continent at the start, then the plate id) for collisions.
- `spread()`, `pairs_within()`: crust beyond `THICKEST` shared over the same plate's continental samples within a widening radius, each taking only what fits.
- `opened()`: ground no plate covers becomes ocean of age 0 on the plate beside it.
- `thinned()`: thick crust relaxes towards `NORMAL_THICKNESS`.
- `write()`: `next/crust.npz` and the four grids in `crust/`.
- `on_grid()`, `resampled()`: age (from ocean samples), thickness and `then` (from continental ones) at the tectonics resolution, then bilinear onto a finer grid; refuses a phase without `next/crust.npz`.
- `ocean_ages()`: ocean ages with the land NaN.
- `isostasy()`: (ρm − ρc)/ρm, metres of rise per metre of root.

### `growth.py`

Ranges grown against the uplift by the stream power law (see *Ranges grown from uplift*).

Constants:

- `GROWTH`: Myr grown; `STEP`: Myr a step.
- `ERODIBILITY`: k, 1/yr for A in m² and m 0.5 (Cordonnier et al. 2016), at `REFERENCE_RESOLUTION` degrees; scaled by (reference / resolution)^`RESOLUTION_EXPONENT`.
- `AREA_EXPONENT`: m.
- `PLATEAU_HEIGHT`, `PLATEAU_RAMP`, `PLATEAU_SMOOTHING`, `PLATEAU_SPREAD`, `PLATEAU_RELIEF`: m (on Earth), m, km, km and the share of the fold relief kept on a plateau; `PLATEAU_LOWEST`, `PLATEAU_FREQUENCY`: the lowest plateau as a share of `PLATEAU_HEIGHT`, and the noise that varies it by region; `ROCK_SPREAD`, `ROCK_FREQUENCY`: the erodibility noise.

Functions:

- `grown()`: the heights after `GROWTH` Myr, from the base, the uplift (m/yr), the grid, the radius (m), a seed for Rho8, the floor no cell is eroded below, the root (m of crust beyond normal) and its growth (m/yr), the share of cut rock the root replaces, the plateau height (m, gravity-scaled by the caller) and `thick` (0..1, where dry ground is not smoothed); `progress(done, total)` after each step.
- `averaged()`: two box means over a width in km.
- `levelled()`, `strength()`, `plateau_levels()`: the plateau levelling, the rock strength and the plateau height per cell (a share of `PLATEAU_HEIGHT`) of *Mountain ranges refined*.
- `eroded()`: one implicit step on land (z > 0), sea as base level 0 and left as it is, no cell below the floor; `dryness` fills closed basins that share of their depth down to `rain.BASIN_KEPT` × dryness below their spill level (see *Dry plateaus*, *Plateau interiors*).
- `smoothed()`, `RAIN_EVERY`, `DRY_SMOOTHING`: the dry-ground diffusion and how often the rain is found.

### `rain.py`

The rain shadow the growth erodes under (see *Dry plateaus*).

Constants: `RESOLUTION` (degrees of the coarse grid the climb is found on), `SHADOW_SCALE` (m of climb over which the air dries by e), `DRIEST` (the wetness of the driest ground), `DRY_FROM` (the wetness below which ground counts as dry), `BASIN_KEPT` (m below its spill level a fully dry basin keeps, in the growth and in Erosion; see *Plateau interiors*).

Functions:

- `coarsening()`, `blocks()`: the coarse grid's factor (a divisor of the grid) and a block reduction.
- `shadow()`: m of climb from the sea per cell; `wetness()`: 0..1 from it; `dryness()`: 0..1 below `DRY_FROM`.

### `phase.py`

Reading one tectonics phase as shamash-core lays it out, the input of every algorithm here:

```
<phase>/gplates/tectonics.json         duration, step, the plates' rotations
<phase>/reconstructed/<kind>_<t>Ma.geojson   plates and continents every step
<phase>/next/plates.geojson            the present with gaps shared along ridges
```

Geometries are lon/lat shapely shapes within [-180, 180], keyed by plate id.

Functions:

- `plates()`: {plate_id: geometry} of a GeoJSON of plates; a plate in several features (or parts) becomes one geometry.
- `land()`: All continents of a GeoJSON as one geometry.
- `times()`: Every snapshot time of the phase, oldest first.
- `present_land()`: the continents at 0 Ma as one geometry; `drawn_land()`: polygons in GeoJSON coordinate form as one, each `buffer(0)`ed like `land()`'s, since a hand drawing may cross itself.

### `plates.py`

Phase-1 plates, their motion and continents, generated from a convection
flow field; see *Generated plates* above. `generate` returns plates as
(plate id, shapely parts), motion as {plate id: {direction, speed, spin}},
continents as lists of parts, the potential phi, the flow in m/s and the
fitted spins in rad/s keyed by label. `moving` is its tail, shared with
`fitting.fit`; `towards` blends one well; `split(..., whole=)` keeps held
land whole.

### `fitting.py`

Plates fitted to drawn continents; see *Fitted plates* above.

Constants:

- `DEGREE_TO_FREQUENCY`: noise frequency per convection degree.
- `FLOW_OCTAVES`: octaves of phi and psi.
- `ROTATIONAL_SHARE`: weight of the toroidal (psi) flow against the
  poloidal (phi).
- `MIN_PLATE_SHARE`: surface share under which a Morse-Smale piece merges.
- `SPIN_PENALTY`: ridge weight on spin about a plate's centre, per unit of
  the plate's weight.
- `FASTEST_TURN`: deg/Myr, the fastest a plate may turn.
- `MAX_PLATE_SHARE`: surface share over which a plate is split.
- `PLATES_PER_DEGREE_SQUARED`: big plates kept per degree^2.
- `SPLIT_FREQUENCY`: the splitting field's frequency, times
  `DEGREE_TO_FREQUENCY` x 3 (a fixed 3, not the planet's degree).
- `MICROPLATES_PER_PLATE`: microplates seeded per big plate.
- `MICROPLATE_AREAS`: smallest and largest microplate, as surface shares.
- `MICROPLATE_EXPONENT`: N(>A) proportional to A^-exponent (Bird 2003).
- `MICROPLATE_ROUGHNESS`: relative wobble of a microplate's radius.
- `MICROPLATE_SPIN`: a microplate's extra spin, relative to its host's.
- `JUNCTION_WEIGHT`: how much likelier a triple junction seeds a microplate
  than the most convergent boundary.
- `CONTINENT_BIAS`, `CONTINENT_FREQUENCY`, `CONTINENT_OCTAVES`: the pull
  towards downwellings, and the continent noise's frequency (relative to the
  flow's) and octaves.
- `MIN_CONTINENT_SHARE`: surface share under which a continent is dropped.
- `SMOOTHING_CELLS`: simplification tolerance, in cells.
- `FIRST_PLATE_ID`: 101, as shamash-core numbers drawn plates.
- `SECONDS_PER_MYR`: Julian years.

Functions:

- `velocity()`, `gradient()`: the flow and the lon/lat gradient (central
  differences; the east step is held at cos(lat) >= 0.05 near the poles).
- `steepest()`, `basins()`, `morse_smale()`, `components()`: the
  Morse-Smale pieces (8-neighbour steepest step, pointer jumping,
  4-neighbour connected labelling by min-label propagation).
- `borders()`, `merged()`, `rigid()`, `split()`, `with_microplates()`: the
  plate-building passes.
- `fitted_rotations()`, `rigid_fit()`, `speed_scale()`: the rotations and
  the speed scaling.
- `rings()`, `plate_motion()`: a plate's parts as coordinate rings, and
  {plate id: its direction, speed and spin} from the fitted rotations.
- `plate_polygons()`, `continents()`, `cell_boxes()`: the shapes.
- `write()`: `seed/{plates,continents}.geojson` with `PLATEID1` (plates
  with their `direction`, `speed` and `spin`), and
  `convection.asc` plus `flow.geojson` (the flow as 5-deg arrows, through
  `climate.arrows`).
- `summary()`: counts and shares for the log line.

Reconstruct one tectonics phase: the plates and continents drawn at `duration` Ma, each plate turned about its Euler pole at a constant rate until the present (0 Ma).

Its input is what `shamash map tectonics` writes into <phase>/gplates/: tectonics.json (duration, step, every plate's pole and total angle), plates.geojson and continents.geojson (lon/lat, densified to 1 deg). It splits each continent along the plates it lies on, resolves the slivers of imperfect snapping, and writes:

- <phase>/reconstructed/{plates,continents}_<t>Ma.geojson every `step` Myr from `duration` to 0 Ma, which shamash-core brings back into QGIS and Inkscape. The 0 Ma pair is also the plates in present-day coordinates, as GPlates keeps features, so GPlates opens them beside rotations.rot. - <phase>/next/{plates,continents}.geojson: the 0 Ma state as the drawing of a next phase (`ridges.next_state`).

Overlap and gap are reported as a percentage of the surface, for the drawing too: plates that should tile the globe show 0% of each there, and a large overlap is an edge read the wrong way round (one wider than 180 deg).

Functions:

- `snapshot()`: {(plate_id, name): polygons} of features, ((plate_id, name), pieces) pairs as drawn at `duration` Ma, turned to t Ma; plate 0 and plates without a pole stand still.
- `drawn_shape()`: a drawn plate or continent as it is read: made valid, `tiling.cleaned`, folded into ±180°.
- `split_continents()`: ((plate_id, name), polygons) per piece of a continent on a plate, carried by that plate; whatever lies on no plate stays fixed (plate 0), with a warning.
- `times()`: duration, duration - step, ..., 0 Ma.
- `write_geojson()`: pieces: ((plate_id, name), polygons) pairs, one feature each.

### `ridges.py`

A phase's present as the drawing of the next one: rigid plates made to tile the globe again. Where they overlap, the plate carrying more continent keeps the ground, as oceanic crust is what subducts; where they pulled apart, the gap is new seafloor, shared between the plates around it along the line equidistant from them -- the mid-ocean ridge.

Constants:

- `RIDGE_SAMPLING`: Spacing, degrees, of the points along a gap's edge from which its new seafloor is shared out between the plates around it.

Functions:

- `next_state()`: The present as the drawing of a next phase: (plates, continents, seafloor). Plates are made disjoint, the one carrying more continent keeping an overlap, and grown over the gaps between them (`ridged`); continents that touch are merged into one landmass each, under the name of their largest part. seafloor is the share of the surface the gaps covered.
- `ridged()`: Plates grown over the gaps between them, each gap shared out along its ridge. Returns ({key: polygons}, the share of the surface the gaps covered). Unions are snapped to `rotation.JOIN_GRID` and each plate is `tiling.cleaned` (see *Needles in the next snapshot*); `polygonal()` keeps an overlay's polygons. Distances are taken in the lon/lat plane, so a ridge near a pole is skewed towards it, and a gap cut by the antimeridian is shared out on each side separately.

### `motion.py`

A plate's motion as shamash shows it in QGIS, and back: `direction` (degrees clockwise from north), `speed` (mm/yr) and `spin` (degrees per Myr, anticlockwise seen from above) at the plate's centre. The one definition shamash-core and `plates.py` both use, so the centre cannot differ between them.

Constants:

- `DENSIFY_DEGREES`: longest edge, degrees, rings are split to before their vector area is summed (edges are straight in the lon/lat plane they were drawn in).
- `METRES_PER_MYR_PER_MM_PER_YEAR`: 1000.
- `KEYS`: the three attribute names, in order.

Functions:

- `unit()`: unit vectors of lon/lat in degrees.
- `densified()`, `shoelace()`: a ring split to `DENSIFY_DEGREES`, and its signed area in the lon/lat plane (positive anticlockwise).
- `vector_area()`: half the sum of r_i x r_i+1 around a ring: by Stokes on the sphere, the integral of r dA over the region it encloses.
- `centre()`: the plate's centre, the normalised vector area of its polygons (GeoJSON coordinate form, exterior then holes), each ring oriented by its shoelace sign and holes subtracted; refuses a plate with no area.
- `east_north()`: east and north unit vectors at a point (east along y at a pole).
- `attributes()`: {direction, speed, spin} of a rotation vector omega (rad/Myr) at a centre on a sphere of the radius: v = omega x c (Cox & Hart 1986), spin = omega . c.
- `omega()`: the rotation vector back from the three: (speed / R)(c x heading) + spin c.

### `rotation.py`

Plates turned rigidly about their Euler poles, as lon/lat polygons.

A finite rotation about a pole carries every point of a plate along a small circle around it (Cox & Hart, *Plate Tectonics: How It Works*, 1986, ch. 4); the rotation matrix is Rodrigues'. Turning the vertices is the easy part; the result has to come back as lon/lat polygons within [-180, 180], cut at the antimeridian and closed through a pole a plate now covers. So a polygon is first cut into `CELL`-degree pieces, each far smaller than a hemisphere: each ring of a turned piece then runs the short way between its vertices and winds around a pole either not at all or once. When it does, it is closed through the pole on its inside, which its orientation tells: a rotation keeps it, and the lon/lat plane it was drawn in shows it.

An edge turned within its own great circle's plane -- a meridian edge turned about an axis on the equator 90 deg from it, as an arrow drawn along a meridian does -- passes exactly over a pole, where longitude is undefined. Every rotation is therefore composed with `NUDGE`, a turn too small to see, so that no edge does; one passing close by is split until its way around the pole is followed.

Constants:

- `CELL`: Size, degrees, of the pieces a polygon is cut into before it is turned.
- `DENSIFY_DEGREES`: Longest edge, degrees, of a piece: as long as the drawn edges are.
- `WIDEST_STEP`: An edge turned to span more longitude than this is split along its great circle, so its path around a pole is followed, not cut short.
- `SPLITS`: How often such an edge is halved before it counts as passing over a pole.
- `JOIN_GRID`: Grid, degrees, the turned pieces are joined on (snap rounding): pieces next to each other share an edge only to the last few bits, and joined exactly they would leave cracks through the plate.
- `NUDGE_POLE`: Generic axis and angle, degrees, of the turn every rotation is composed with; 1e-6 deg is about 11 cm on Earth.

Functions:

- `matrix()`: The rotation by `angle` degrees, right-handed about the pole at (pole_lat, pole_lon) degrees, as a 3x3 matrix (Rodrigues' formula).
- `unit()`: (n, 3) unit vectors of lon/lat arrays in degrees.
- `lonlat()`: (lon, lat) arrays in degrees of (n, 3) vectors.
- `folded()`: A lon/lat shape folded into [-180, 180]: what lies beyond the antimeridian, as a ring unwrapped across it does, moves 360 deg back.
- `pieces()`: A lon/lat geometry within [-180, 180] cut along the `CELL` grid, every edge split to `DENSIFY_DEGREES` in the plane it was drawn in. Pieces next to each other share their vertices, so they join up again once turned.
- `rotated()`: The pieces turned by a rotation matrix, as polygons within [-180, 180] x [-90, 90]. `what` names them when an edge cannot be followed.
- `_ring()`: One drawn ring turned, as a polygon in one continuous run of longitude, closed through the pole it winds around if it does. The closure runs along the meridian of the vertex nearest that pole (see *Needles in the next snapshot*, the pole).
- `_unwrapped()`: (longitude as one continuous run, latitude) of turned vertices.
- `_signed_area()`: Shoelace area of a closed ring: positive when anticlockwise.
- `_followed()`: Turned ring vertices with every edge spanning more than WIDEST_STEP of longitude split along its great circle until none does.

### `relief.py`

The heights as a coloured, shaded image (see *Relief*).

Constants:

- `RAMP`: (m, "#rrggbb") stops, interpolated linearly, clamped at both ends.
- `AZIMUTH`: degrees, the sun's direction.
- `LAND_LIGHT`, `SEA_LIGHT`: (base, span) of the brightness, base + span × hillshade.

Functions:

- `coloured()`: (rows, cols, 3) RGB of heights by the ramp.
- `write()`: relief.png, opaque RGBA, from heights in m and the body's radius in m.

### `seafloor.py`

Seafloor depth from age. The ages come from the crust (`crust.py`) since 2026-12-08; the model before, ages from the distance to the ridge and to the plate's edge, is in git history.

Depth is GDH1, Stein & Stein 1992, https://doi.org/10.1038/359123a0: 2600 + 365 sqrt(t) m below 20 Myr, 5651 - 2473 exp(-0.0278 t) m after.

Constants:

- `INITIAL_AGE`: Myr: how old the ocean of a first snapshot is when its plates start to move.

Functions:

- `depth()`: Metres below sea level for a seafloor age in Myr (GDH1).

### `tiling.py`

How well a phase's plates tile the globe: the share of the surface they overlap on and leave uncovered, measured in Lambert's cylindrical equal-area plane, and the slivers of imperfect snapping along their shared edges, resolved without asking. Rigid plates that tile the globe when drawn overlap where they converged and leave gaps where they diverged, by the same area.

Constants:

- `SPHERE`: The whole sphere in the plane of longitude and sine of latitude.
- `NOTICEABLE`: Overlaps and gaps in a drawing smaller than this fraction of the surface are not listed one by one (about 51 000 km2 on an Earth-sized world).
- `LISTED`: How many of them are printed, largest first.
- `SLIVER_SHARE`: An overlap or gap is a sliver of imperfect snapping, resolved without asking, when it is under this share of the smallest plate it touches. On the first real drawing every one of 205 slivers was 4% or less, and the two real mistakes (a plate drawn twice, a small plate drawn inside a big one) were 98% and 99%.
- `SLIVER`: Fragments smaller than this (square degrees) are slivers of a boundary drawn slightly off, not land.

Functions:

- `invalid_reason()`: shapely's reason a GeoJSON geometry is invalid, or None; shamash-core's `gpkg.read_layer` refuses a drawn polygon with it (2026-12-10, desktop 0.4.3-rc.1), so core gets the check without importing shapely.
- `parts()`: The polygons of whatever an overlay returned, slivers dropped, and sliver holes filled.
- `cleaned()`, `NEEDLE`: needles and cracks narrower than twice `NEEDLE` degrees removed by a closing and an opening, then snapped to a grid (see *Needles in the next snapshot*).
- `surface_fraction()`: Area on the sphere, as a fraction of it: lon/lat polygons measured in Lambert's cylindrical equal-area plane (longitude, sine of latitude).
- `tiling()`: (overlap, gap) of {key: polygons}, as fractions of the surface.
- `plate_label()`: A plate as the user finds it in QGIS: id, name and fids.
- `drawn_world()`: Where plates are drawn: shamash-core holds them within the polar limit.
- `without_slivers()`: The drawing, (plate_id, name, shape, fids) tuples, with the slivers along its shared edges resolved, and how much of the surface that moved: (drawn, overlap, gap). An overlap sliver stays with the plate of lower id; a gap sliver joins the neighbour it shares the longest border with. Anything larger is left as drawn.
- `drawing_problems()`: Every noticeable overlap and gap between the drawn plates, largest first, located and naming the plates' ids and QGIS fids.

**`phase.merged_land(path, distance)`** (2026-12-12, for shamash's Merge continents): a continents GeoJSON as one geometry, closed by `distance` degrees (each polygon grown on its own, unioned, shrunk), clipped to the globe. Display only; nothing here reads it.

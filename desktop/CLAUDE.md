# CLAUDE.md

shamash-desktop: an **experiment** (started 2026-11-07). One fullscreen Electron app whose interface is also the web frontend: Angular 22 talking to shamash-server over HTTP, styled as gui's palette extended toward "Micro Design" (technical-drawing hairlines, leader labels, spec tables). The rest of the monorepo's rules apply: plan first, no new dependency without Fabian's approval, no comments, fail loudly, verify by running.

## The bet, and how it ends

`../server/CLAUDE.md` records why `server/web` chose React over Angular: all derivation happens on the server, so signals and Reactive Forms have nothing to do. This experiment tests the opposite. **Exit criterion:** either desktop/ replaces `server/web` (one frontend, served by the server and wrapped by Electron), or desktop/ is deleted. Two frontends for one API is not an end state.

## Architecture

**Electron is only a window and a process supervisor.** `electron/main.mjs` gets a free port, spawns `shamash-server --host 127.0.0.1 --port N` with `SHAMASH_WEB_ROOT=dist/browser`, waits for `/healthz` (15 s), and loads `http://127.0.0.1:N/` in a frameless fullscreen sandboxed window. The server already serves any SPA from `SHAMASH_WEB_ROOT` (`../server/src/shamash_server/app.py` `_serve_web`), so desktop and web are the same bytes on the same origin: no preload, no IPC, no Node in the renderer. A sidecar that fails to start, or dies while the window is open, shows an error box and exits 1; quitting kills it. `SHAMASH_SERVER_BIN` overrides the binary (default `../server/venv/bin/shamash-server`). Keys come from a hidden application menu: Ctrl+Q quit, F11 fullscreen, Ctrl+R reload, Ctrl+Shift+I devtools.

**Code is shared from `server/web`, not copied.** The tsconfig alias `@web/*` → `../server/web/src/*` imports the framework-free modules: `api/client.ts` (fetch + `ApiError`), `api/types.ts`, `api/generated/entities.ts` (so server's `make gen` updates both frontends) and `lib/{format,colors}.ts`. Never import a React module through it. `toDraft` and the 422 field highlighting were ported into `state/world.ts` because their originals live in zustand/React files.

**Assets outside the workspace go through `scripts/shared.mjs`.** Angular refuses asset inputs outside the workspace root, so npm's `prebuild` and `predev` copy the 3270 font, favicon and the docsify shell (`/docs/`, which `_serve_web` requires) from `../server/web/public` into `shared/` (gitignored) before every build and dev run. It was a Makefile target until 2026-11-11; Node's `fs.cpSync` runs on Windows without make, rm or cp, and a missing source exits 1.

**State** (`src/app/state/world.ts`) is the web app's model in signals: the draft is what the user edits and posts; the snapshot is what came back. Edits debounce 120 ms into `settled`, a `resource()` computes it, and a `linkedSignal` keeps the last good snapshot through loading and errors, the job `keepPreviousData` plus the ref do in React. Zoneless change detection.

**Pages**: one standalone component per page in `src/app/pages/`, registered with its function key in `PAGES` (`app.routes.ts`), like gui's `pages/__init__.py`. F2 system, F3 datasheet, F4 files, F5 map, F9 toggles dark/paper. Esc is not global (it used to go home, like gui): in the map it restarts a drawing.

## The map editor (F5, M2, 2026-11-08)

Fabian chose **editor** over viewer: the map is meant to replace QGIS for what shamash reads from drawings (plates, continents, areas, fixed cities). Hence OpenLayers (`ol` 10.11.0) and `proj4` 2.22.0, not a hand-drawn SVG map. The server side is `../server/CLAUDE.md` *Map projects*, the GeoPackage writer `../core/CLAUDE.md` *Writing drawings without QGIS*. The project root comes from `SHAMASH_PROJECT_ROOT` in your environment; Electron passes its environment to the sidecar.

- **Split**: `map/editor.ts` (`MapEditor`, a plain class owning the OpenLayers map, layers, interactions and writes), `map/api.ts` (the project routes, errors as `@web`'s `ApiError`), `map/geometry.ts` (the seam rules), `map/styles.ts` (Micro Design for canvas: tokens read from the CSS custom properties, re-read when `data-theme` flips), `pages/map.ts` (the Angular UI around it).
- **Coordinate systems per body**: `shamash:<body>:geographic` is degrees with `metersPerUnit` = 2πR/360, so the scale bar measures on the body, not Earth. The north/south views are proj4 polar stereographic variant A (core's polar CRSs), extent ±2R (the equator), each with its hemisphere as `worldExtent`. **Rasters use a second, non-global geographic projection** (`:raster`, same proj4 definition): reprojected from the global one, OpenLayers' triangulation tried to wrap at the antimeridian, drew only a strip of the polar view and threw `reading '3'` on every frame in production builds. A thin line along the antimeridian remains in polar views, where the image's two edges meet.
- **The view is refitted on every resize until the user pans or zooms** (`keepFitted`), and the View needs `showFullExtent: true`. Without either, the first fit happened while the layer list was still rendering, and OpenLayers would not zoom out past the projection's height: 245° of 360° showed.
- **The seam**: drawings are stored folded into [-180, 180] and shown unwrapped (`unwrapped`, core's short-way rule per ring), so a band across the antimeridian stays one shape. Before a save, every vertex is folded, and in the equirectangular view an edge wider than 180° is refused in the client with the reason. In polar views the check is skipped: the projected longitudes jump by 360° at the seam even for a short edge. Polar caps drawn in a polar view are stored as drawn; their equirectangular display is not closed through the pole (core closes them; the display does not yet).
- **Writes**: one request per draw, modify or delete, with the file's ETag; the ETag map is keyed by `file`, since plates and plate-continents share one. On 412 every drawing reloads and the banner says why.
- **Defaults**: basemap `dem`, then `height`, then `map` (an unpainted `map.png` is transparent, i.e. black); drawings hidden until shown or edited; labels only when there is something to say (a plate's id and name, an area's fid and name, a city's name).
- **Verified 2026-11-08** on copies of `~/Dev/shamashtest/ea-test`: rendering (whole globe, DEM, rivers, roads, plates, both polar views, paper theme) by Electron screenshots; the write paths and every refusal by curl against the same server; QGIS 4.2 opening an edited QGIS file and a server-created one, both with the body's CRS; `shamash map hydrology --area 2` running on an area written through the API. **Not verified: drawing, moving and deleting with a mouse in the UI.** Synthetic input into Electron (hidden window: no hover, no drag-pan; visible window: resized by the window manager) never produced a usable click sequence; check by hand.
- **Not yet**: undo, the climate `.asc` grids, the 16-bit DEM, rerunning jobs after an edit, closing polar caps in the equirectangular display. The map route is not lazy-loaded; it costs the other pages ~135 KB gzipped.

## Style

Tokens in `src/styles/tokens.css` (dark = gui's black/`#f2c318`; `data-theme="light"` = paper: off-white, ink, yellow only as accent), primitives in `src/styles/micro.css`: `.micro` labels (IBM Plex Mono Light, uppercase, tracked), `.bracket` corner brackets, `.ruler`, `.dot`, `.key-button`. 3270 stays for titles and values; Plex Mono (OFL, `public/fonts/`, from fontsource 5.2.6, latin subset) is the small text. Full yellow marks only what is active.

## Known limits of M1

- List and map fields (`atm_composition`, `moons`) are read-only in the datasheet; there is no YAML tab yet.
- No entity creation, settings, stored worlds, or the gui's map pipeline. The pipeline needs server job routes with a streamed log first.
- No packaging. Dev runs on Linux and, since 2026-11-11, Windows: `main.mjs` picks `venv/Scripts/shamash-server.exe` there, and the README has the pip venv (no uv). Checked on Windows 11: `npm start` builds, Electron's server answers `/healthz`, and closing the window leaves no Python process.
- npm 12 blocks install scripts: after `npm install`, Electron's binary needs `node node_modules/electron/install.js` once.

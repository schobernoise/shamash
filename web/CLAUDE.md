# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview

shamash-web is the browser UI for **shamash-server** (`~/Dev/projects/shamash-server`), which wraps the **shamash-core** engine (`~/Dev/projects/shamash-core`). React 19 + TypeScript on Vite, talking to the server and nothing else — no physics runs here. It was `frontend/` inside the single `shamash` repo until the split on 2026-10-06; its history up to then is in shamash-core's git log.

**Two remotes**, same convention as shamash-core: `origin` (`dev.fs.or.at`) takes every commit, `codeberg` only tagged releases; tags go to both.

## Setup and commands

```bash
make install      # npm install
make dev          # Vite on :5173, proxying to SHAMASH_API_URL (default http://127.0.0.1:8000)
make build        # tsc --noEmit && vite build
make gen          # regenerate src/api/generated/ against a running server
docker compose up --build    # nginx on :8080; needs SHAMASH_SERVER_URL, see below
```

Run shamash-server's `make run` in another shell for `make dev`. Vite proxies `/v1`, `/healthz` and `/openapi.json`, so development never exercises CORS.

**The generated client follows the server's pinned engine.** `src/api/generated/entities.ts` comes from `GET /v1/schema/entities`, which is derived from shamash-core's models — so whenever shamash-server bumps its `shamash-core` pin, run `make gen` against it and commit the result. It was already stale once: at the split it lagged two core commits of description text and one `required` flag.

**Only `src/api/generated/` and the vendored docsify/KaTeX carry comments.** Their JSDoc comes from the server's OpenAPI descriptions and `scripts/generate.ts`'s templates and is rewritten by `make gen`. Everything else carries none (two `eslint-disable-next-line` pragmas aside); reasoning lives in this file.

## Architecture

**The architecture is a consequence of the 18 ms compute.** Every edit debounces (~120 ms) into one `POST /v1/world:compute`, and the response replaces a single immutable snapshot that the whole UI renders from. There is no physics on the client, no incremental invalidation and no derived-value graph — the reactive graph is `god.summons()` plus lazy `@property`, and it lives on the server. This is also the argument that settled React over Angular: signals and Reactive Forms are Angular's real strengths here and neither has any work to do.

- **The draft and the snapshot are two different worlds, and conflating them breaks the app.** The *draft* (`state/store.ts`) is what the user edits and what gets POSTed; the *snapshot* is what comes back computed. The snapshot never overwrites the draft — that is a feedback loop — and the draft never holds a computed value. `toDraft()` strips computed keys using the generated schema; the server would ignore them anyway (core's `_build_entity` filters against `dataclasses.fields`), but showing an "input" full of unsettable numbers is its own lie.
- **`keepPreviousData` is load-bearing, and it is not enough by itself.** It holds the previous result while a request is in flight, so a keystroke never blanks the screen. It does *not* hold it on an **error** — TanStack Query drops `data` — so `useComputedWorld` keeps the last successful envelope in a ref and falls back to it. Without that, one mistyped id wipes the entire interface, which is the opposite of what the app is for.
- **Codegen has two halves and only one comes from OpenAPI.** `scripts/generate.ts` runs `openapi-typescript` for the envelope, `Quantity` and the error body, then fetches `GET /v1/schema/entities` and emits `src/api/generated/entities.ts`. The second half is not optional: shamash-server's `schemas.py` types `Entity` as `extra="allow"` deliberately, so OpenAPI describes **zero** entity fields. The generated schema is what drives every panel generically — 54 fields and 70 computed properties across 7 types, rendered by one component. Regenerate with `make gen` (needs a running shamash-server) after touching any dataclass field or `@PropertyMeta`. Both generated files are committed so a cold clone builds.
- **Units come off the response, not the schema.** `export_unit` may be context-dependent (`orbital_distance_unit`: ASol around a star, km around a planet) and the schema reports that as unresolvable rather than guessing. The response has already resolved it, so `unitOf(value)` reads `{value, unit}`.
- **`?diagnostics=true` is on by default in the UI**, and it is the reason a blank cell is never ambiguous: a property that raises is otherwise silently omitted. The status bar counts them (3 on the seed world) and the matrix tab can filter to them. Pointing `Planet.parent_star` at a missing id is instructive — it does *not* 422, it degrades to ~35 unavailable properties across the world, because the failures are inside `_dump_entity`'s per-property guard (the count moves whenever the model grows a property). The **orbit's** `parent_celestial_object` is the one that 422s, because `orbital_distance_unit` sits outside that guard.
- **The orbit diagrams animate a schematic sweep, deliberately.** The ellipse, the focus placement and the apsis markers are real. The body's position in time is not: that needs true anomaly, and `Orbit.true_anomaly` raises `NotImplementedError` because there is no epoch model — inventing a Kepler solver in the frontend would both inline physics belonging in the engine's `naturedynamics` backend and quietly answer a modelling question the roadmap has not asked. Only the *relative* rate between orbits is real, from `orbital_period`. The legend says "sweep schematic".
- Cells flash on change by comparing the **rendered string**, not the value: every response deconstructs into fresh objects, so identity comparison flashes everything, and a deep compare flashes on a change in a digit the cell does not show.
- CodeMirror is ~two thirds of the bundle and only the YAML tab needs it, so that route is `lazy()`-split (405 KB main / 124 KB gzipped). Its update listener cannot tell a programmatic dispatch from a keystroke, so `CodeEditor` guards the seeding write with a ref — without it the editor reports itself dirty before anyone types.
- **The Live View is the system on one scale.** Orbit distances and the habitable zone share a scale, so "is this planet in the zone" is something you look at. Three things are deliberately *not* to scale, and the caption says so: body sizes (the Sun is 1/107th of an AU across), moon orbits (drawn at a fixed 26 px — the Moon is 0.0026 AU, a quarter of a pixel), and time, compressed so the outermost orbit takes ~20 s. The period *ratios* are real, so a moon laps its planet the right number of times.
- **Body colour comes from the model, never from a palette** (`lib/colors.ts`): a star wears `star_color`, a planet wears its atmosphere's `sky_color` — the closest thing the model has to "what that world looks like" — a moon is grey, and a planet with **no** atmosphere is a darker grey, because the absence is the information. The atmosphere is found by matching `parent_moon_or_planet`, the same direction core's `god.summons_companion` searches.
- **A browser-saved world is a real world file but not byte-identical to `shamash -p`.** The draft is posted as JSON and JavaScript has one number type, so a whole-number float loses its trailing `.0` (`1260000000.0` → `1260000000`): 2 lines out of 378 on the seed world, numerically identical and reloading to the same value. Closing that gap would need a YAML serializer on the client, i.e. a second implementation of the loader's opinions. The *API's* own JSON round trip is byte-identical — this is a client-side limit, so don't go looking for it in shamash-server's `payload.py`.
- All styling is CSS custom properties on `:root` in `styles/global.css`, light and dark, so the look can be replaced without touching a component.

**Property docs are a docsify shell here, content from the server.** `public/docs/` holds `index.html`, the home `README.md`, `theme.css` and the vendored docsify/KaTeX (fetched once and committed, not CDN-loaded, so the container is self-contained). The per-property pages and `_sidebar.md` ship *inside shamash-core* and shamash-server serves them at `/v1/docs/properties/...`; docsify's `alias` in `index.html` maps `/properties/(.*)` and every `_sidebar.md` there. The sidebar rule is listed first on purpose — docsify takes the first matching key. The targets are **full URLs built from `location.origin`**, because docsify fetches a root-relative target relative to the docs page: `/v1/docs/...` became a request for `/docs/v1/docs/...` and a 404 (found in nginx's access log after reading the minified source had suggested otherwise). Only a target containing `:` or `//` is left untouched. Same origin, so the request still rides the existing `/v1/` proxy in both Vite and nginx. `lib/docs.ts`'s `docsUrl(type, name)` → `/docs/#/properties/{type}/{name}` is the frontend's routing convention; the server only supplies description text and pages.

The popover itself is `components/FieldLabel.tsx`, toggled by a `label.check` in `StatusBar.tsx` next to `diagnostics` (`state/preferences.ts`, `localStorage`-persisted — a UI preference, not world data). A property with no `description` shows no popover at all — no dead links, no placeholder text. Coverage (every description has a page) is enforced by shamash-core's `make test`.

`nginx/default.conf.template` gives `/docs/` its own `try_files ... =404` block: under the SPA fallback a missing static file came back as the app shell's HTML with a 200, and docsify rendered *that* as the page body rather than its own "not found". `vite.config.ts` carries the dev-server equivalent.

## Details by module

Recovered from the comments stripped on 2026-10-09: what the sections above and below did not already say. Add a new note under the module it is about.

**API and state**

- `main.tsx` sets `staleTime: Infinity` and no retries. A world is a pure function of the draft, so a cached result stays correct forever, and a world the API called unreadable will be unreadable the second time too.
- `WorldContext` hoists `useComputedWorld()` so there is one debounce timer. TanStack Query dedupes the request, but the debounce is local state, and five callers would run five timers.
- An unresolvable id is highlighted by scanning the draft for whatever *points at* it. `EntityDoesNotExistError` names the missing id, but the referring field is the only thing the user can fix.
- `api/client.ts` parses YAML by round-tripping it through the API (posted as `application/yaml`), and so does the command bar's file load. A client YAML parser would be a second implementation of the loader's opinions: unit symbols, required fields, the YAML 1.1 exponent trap. The Settings config schema is fetched at runtime rather than generated: it is tiny, and nothing needs it at compile time.
- **Unit factors are pinned from a live `naturedynamics` import, never approximated**: `lib/entities.ts`'s `TO_METRES` and every table in `lib/units.ts`. A wrong `TO_METRES` mis-seeded every "+ Orbit"/"+ Planet"/"+ Moon" default by 11 orders of magnitude. `lib/units.ts` is display only and never feeds the draft, so it cannot change what is posted. An unrecognised unit returns `null`, and callers show the original rather than a wrong number. `"identity"` units have no alternate form and are deliberately absent.
- Unit preferences (`state/preferences.ts`) are client-only and never part of the server-backed `Settings.Config` form. A per-value quick-switch (`useUnitOverrides`) is session-only unless `rememberUnitChoices` is on. Turning that off clears what was already written, so the flag stays honest about what is on disk. The theme is applied at module evaluation, so it is in force before anything renders.

**Components**

- `NumInput` keeps its own text while focused and updates the store only when the text parses: "1.5e" is a legal stop on the way to "1.5e+9".
- **Diagram animation writes the DOM directly in `requestAnimationFrame`, never React state**: at 60 fps across several diagrams a re-render per dot would be the most expensive thing the app does, competing with the recompute that matters. `SystemView` uses an accumulated clock, so changing the speed multiplier does not make everything jump. Its info box shows the last hovered body and is deliberately *not* cleared on mouseleave: bodies drift out from under a still cursor with no pointer event fired, which left the old cursor-following tooltip stuck open. A generous transparent disc keeps a 3 px moon hoverable, and a moon's label goes underneath it, since beside it lands on the planet's label.
- **`FieldLabel`'s popover is `position: fixed` and flush against the label.** Fixed, because `.row`'s `overflow: hidden` (for the label's ellipsis) clips an absolutely positioned popover. Flush, because the popover is a DOM child and stays hovered only if the pointer never crosses a gap: with one, "docs →" is unreachable. It flips above and clamps left using a conservative height estimate rather than a second measuring pass. The native `title` sits on the value, not the row, or it pops up over the description popover.
- `Dialog` uses the native `<dialog>` element, which traps focus and closes on Escape for free. A click whose target is the `<dialog>` itself is a backdrop click, since its children catch every click inside.
- Creation flows:
  - "+ Planet"/"+ Moon" first create an orbit with `strategy: "add"`, which is unambiguous there. `CreateOrbitDialog` is for managing orbits on purpose, where a real choice exists.
  - Defaults come from `default.yml`'s calibrated Earth/Moon/atmosphere (`lib/defaults.ts`) rather than zeros.
  - A companion button is disabled once one exists.
  - Record fields (`atm_composition`) keep their default and are edited after creation.
- **PDF export** (`lib/pdfExport.ts`):
  - Each `[data-pdf-section]` is rasterized separately and flowed across pages like text, rather than as one tall screenshot. Rasterizing rather than serializing the SVGs means live CSS variables resolve and the rAF-driven markers need no special handling. A section taller than a page is scaled to fit.
  - It uses `html2canvas-pro`, not `html2canvas`. The stock library (unmaintained since 2022) hard-fails on the `color(...)` syntax Chrome resolves `color-mix()` to, and silently ate the whole export. Both libraries are dynamically imported.
  - `DatasheetPrintView` stays mounted off-screen, because html2canvas needs real laid-out geometry and the diagrams' rAF loops must already have run. It uses `ReadRow`, since editable-looking inputs in a PDF would be a lie, and leaves `_unavailable` blank. Its system view gets a fixed height, or `flex: 1 1 auto` has nothing to grow into and collapses.
- `YamlTab` and the Settings form seed their editable state once: overwriting it on a later recompute or refetch would discard what the user is mid-way through typing.
- Routing is code-based: eight static tabs need no route generation step.

**Docs site**

- **`/docs/` must 404 on a miss, never fall back to the SPA's `index.html`.** Otherwise docsify renders the app shell's HTML as a page, and its nested-sidebar probe (`loadSidebar` tries `_sidebar.md` in the current directory before the root one) gets HTML back and renders it as the sidebar. nginx has `location /docs/ { try_files $uri $uri/ =404; }` ahead of the SPA fallback, and `vite.config.ts` carries the dev-server equivalent, since Vite falls back to `index.html` for any unmatched GET. Bare `/docs` also needs it there, or a popover's "docs →" link lands on the app's own Not Found route.
- KaTeX runs in docsify's `doneEach` hook: docsify never reloads the page after the first load, so a run-once script would typeset only the first page visited.
- `public/docs/theme.css` hand-copies `global.css`'s dark token *values* rather than sharing the file. `global.css` is bundled by Vite into a hashed asset, while this is a static page outside that pipeline. vue.css exposes only `--theme-color` as a variable, so matching means overriding its selectors.
- The light theme applies two ways: the OS media query, guarded so an explicit "dark" wins, and `[data-theme]` from the theme button. "system" stamps no attribute.

## Docker

`Dockerfile` builds with Node and serves `dist/` from `nginx:alpine`. The config is a **template**: the image's entrypoint runs every `/etc/nginx/templates/*.template` through `envsubst` into `conf.d`, substituting only variables that are *set* — so nginx's own `$uri`/`$host` survive, and an unset `SHAMASH_SERVER_URL` stays a literal `${...}`, which nginx refuses to start on (`unknown "shamash_server_url" variable` — checked). That is the intended loud failure.

- `SHAMASH_SERVER_URL` — scheme, host, port, **no trailing slash**: `proxy_pass` takes a variable, and with a variable any path part replaces the request URI instead of prefixing it.
- `NGINX_RESOLVER` — defaults to `127.0.0.11`, Docker's embedded DNS. A variable `proxy_pass` resolves at request time *through this resolver*, not `/etc/hosts` — so `extra_hosts` names like `host.docker.internal` do not resolve; use a container name on a shared network, a real DNS name with a real resolver, or an IP literal. The variable is there because a static upstream makes nginx refuse to start if the server isn't up yet.
- `docker-compose.yml` passes `SHAMASH_SERVER_URL` through **without a value** (`- SHAMASH_SERVER_URL`), so an unset one stays unset in the container and nginx refuses to start. Don't turn it back into `${SHAMASH_SERVER_URL:?...}`: compose evaluates that on every command, so `docker compose down` refused to run without a server URL it never uses.
- `docker-compose.yml` joins the external network `shamash`, which shamash-server's compose creates, so the server is `http://server:8000`. A server on another host needs neither the network block nor anything else changed.

---
tags:
title: Development
cover:
draft: true
updated: 2026-12-11T20:00:00
---
## Facts

### The monorepo
- One git repository, `shamash`, since 2026-10-21; it merged the repos shamash-core, shamash-orogen, shamash-gui and shamash-server with their histories.
- `git log --follow` reaches past the merge: each old repo's last commit before the merge moves it into its directory.
- Each package directory keeps its own `pyproject.toml` (or `package.json`), `Makefile`, `README.md` and `CLAUDE.md`.

### Layout
- `core/`: shamash-core, the engine and the `shamash` CLI (Python). See [[development/shamash-core|shamash-core]].
- `orogen/`: shamash-orogen, tectonics, terrain, climate, erosion, hydrology, deserts and networks on a lon/lat grid (Python). See [[development/shamash-orogen|shamash-orogen]].
- `server/`: shamash-server, the FastAPI HTTP layer around core. See [[development/shamash-server|shamash-server]].
- `desktop/`: shamash-desktop, the one frontend: Electron around an Angular UI; the same build is what the server's image serves in a browser. See [[development/shamash-desktop|shamash-desktop]].
- `docs/`: every markdown page (property pages, layer and sources pages, the app's pages, guides, calculations); `docs/index.md` is the home page.
- `paper/`: the LaTeX paper (`shamash-methoden.tex`, `references.bib`, `figures.py`, `figures/`, a `Makefile`); the root `CLAUDE.md` still names it `docs/paper/` (it sits at the repository root in the current working tree).
- `gui/` (PySide6 executables) was discontinued and removed on 2026-11-20; its code is in `git log -- gui`, its last executables (v0.3.0) stay on Codeberg.
- `server/web` (React) is deleted; desktop/ replaced it on 2026-11-19.
- The pre-merge repos (with core's other branches and a stash) are kept untouched in `~/Dev/projects/shamash-split/`.

### naturedynamics
- A separate repository at `~/Dev/projects/naturedynamics`, not part of the monorepo. See [[development/naturedynamics|naturedynamics]].
- In development it is installed editable from the sibling checkout: `uv pip install --python venv/bin/python -e ../../naturedynamics` (from `core/`).

### How the packages depend on each other
- core depends on `naturedynamics>=1.10` and `shamash-orogen>=0.9.0` (plus `pyyaml`, `ruamel.yaml>=0.18`, `rich`).
- orogen depends on `numpy`, `pillow` and `shapely>=2`; it does not import core.
- server pins core exactly: `shamash-core==2026.12.0`; bumping core is a deliberate edit followed by `make test` and `make gen`.
- desktop talks to the server over HTTP only; Electron starts `shamash-server` as a sidecar process on `127.0.0.1`.
- desktop's generated entity types (`src/api/generated/entities.ts`) are written from the server's `GET /v1/schema/entities`, which is derived from core's models.
- Nothing in core may import from or know about server or desktop.

### Docs build
- Pages are written in `docs/` only; links are relative to their file.
- core's `scripts/copy_docs.sh` copies `docs/development/definitions/properties/` into the wheel as `src/shamash/docs/properties/`.
- desktop's `scripts/docs.mjs` copies all of `docs/` (except `.obsidian` and `attachments`) into `public/docs/`, `index.md` as `README.md`, and generates docsify's `_sidebar.md`.

### Remotes
- `origin` (`ssh://git@dev.fs.or.at:2222/schobernoise/shamash.git`) takes every commit.
- `codeberg` (`ssh://git@codeberg.org/schobernoise/shamash.git`, public) takes only tagged releases.
- Tags go to both remotes.

### Tag prefixes
- `core-v*`, `orogen-v*`, `server-v*`, `desktop-v*`; `web-v*` is the old shamash-web (history only).
- `samples-v*` tags the sample data for `shamash map init` (`samples-v1`: sample Earth and Moon; `samples-v2`: the Earth template).
- A plain `v*` was a release of the gui executables (v0.1.0–v0.3.0); never tag a new plain `v*`, because those executables' self-update reads the newest one.

### Branches
- `main` holds everything up to desktop 0.2.0 and the stability work after it.
- `cultures` holds round I (core's `Culture`, the desktop's Ψ mode), branched off at `c931016`, and is kept off releases until main is stable.
- Feedback rounds are named after the desktop minor version they release as (round 0.3 → `desktop-v0.3.0`); their steps are pre-releases `-rc.N`.

### Development pages
- [[development/shamash-core|shamash-core]]: the engine, the world file and the `shamash` CLI.
- [[development/shamash-orogen|shamash-orogen]]: the geology and climate verbs core runs in-process.
- [[development/shamash-server|shamash-server]]: the HTTP routes, error shape and stored worlds.
- [[development/shamash-desktop|shamash-desktop]]: the Electron + Angular frontend.
- [[development/naturedynamics|naturedynamics]]: the physics formula library.
- [[development/definitions/sources|Sources]]: the papers behind the layers.

### Where the facts come from
- `CLAUDE.md` (root); `core/CLAUDE.md`, *Project overview*, *Setup and commands*; `core/pyproject.toml`; `orogen/pyproject.toml`; `server/pyproject.toml`; `server/CLAUDE.md`, *Project overview*, *Setup and commands*; `desktop/CLAUDE.md`, *Architecture*, *Rounds and versions*; `core/scripts/copy_docs.sh`; `desktop/scripts/docs.mjs`; `git tag`, `git ls-files paper`.

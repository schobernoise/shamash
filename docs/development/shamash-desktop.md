---
tags:
title: shamash-desktop
cover:
draft: false
updated: 2026-12-28T20:00:00
ai-written: true
---


### What it is
- shamash's one frontend: Electron around an Angular UI, with [[shamash-server|shamash-server]] as its backend process.
- The same build (`dist/browser`) is the web frontend the server's Docker image serves.
- Lives in `desktop/`; started 2026-11-07 as an experiment, replaced `server/web` (React) on 2026-11-19.
- Version `0.4.4-rc.6` (`package.json`, `"private": true`).
- Angular 22.2.5, Electron 45.2.3, electron-builder 26.18.1, OpenLayers (`ol`) 10.11.0, `proj4` 2.22.0, TypeScript ~6.0, RxJS ~7.8.
- Every npm package is a devDependency, so electron-builder packs none of them into the asar.

### Install and run
- Needs the server's venv: `make -C ../server venv install`.
- `make install`: `npm install`; once after it: `node node_modules/electron/install.js` (npm 12 skips Electron's binary download).
- `make start`: `npm run build`, then `npm start` (`electron .`), launched maximized.
- `make dev`: `ng serve` on `http://localhost:4200` with hot reload, proxying the API to a server on `:8000` (`make -C ../server run`).
- `npm run gen`: `scripts/generate.mjs` writes `src/api/generated/entities.ts` from `GET /v1/schema/entities` of the server at `SHAMASH_API_URL` (default :8000); the server's `make gen` calls it.
- `prebuild` / `predev` run `scripts/tokens.mjs` (design tokens to `src/styles/generated/tokens.css`) and `scripts/docs.mjs` (the monorepo's `docs/` to `public/docs/`).
- Windows without make or uv: `npm install`, `npm run build`, `npm start`; the server venv is made with pip (core, orogen and naturedynamics editable, the server with `--no-deps`).
- `SHAMASH_PROJECT_ROOT` names the folder whose map projects the map opens.
- Linux executable: `packaging/build-linux.sh` → `release/shamash-desktop-<version>-x86_64.AppImage` (Docker, `ubuntu:22.04`, runs on glibc 2.34+); needs `../../naturedynamics` beside the monorepo or `NATUREDYNAMICS=/path`.

### Architecture
- Electron is only a window and a process supervisor: `electron/main.mjs`.
- The sidecar: `main.mjs` picks a port (the last one used, from `userData/port`, if free), spawns `shamash-server --host 127.0.0.1 --port N` with `SHAMASH_WEB_ROOT=dist/browser` (and `SHAMASH_PROJECT` for the open project), waits up to 15 s for `/healthz`, then loads `http://127.0.0.1:N/` in a sandboxed window.
- In a checkout the server binary is `../server/venv/bin/shamash-server`; packaged, it is `resources/server`; `SHAMASH_SERVER_BIN` overrides both.
- A sidecar that fails to start or dies shows an error box and exits 1; it is killed on `will-quit`.
- No Node in the renderer; the one exception is `electron/preload.cjs`, a `contextBridge` exposing native folder dialogs and a few calls as `window.shamashDesktop`.
- Window controls are Electron's Window Controls Overlay (`titleBarStyle: "hidden"`); the top edge is the drag region.
- `src/api/`: `client.ts` (fetch + `ApiError`), `types.ts`, `generated/entities.ts`; `src/lib/`: `format.ts`, `colors.ts`, `markdown.ts`; imported as `@src/*`.
- `src/app/state/`: signals-based state; `world.ts` holds the draft the user edits and posts and the snapshot that came back (one compute at a time, the newest draft next; a `linkedSignal` keeps the last good snapshot); also `project.ts`, `jobs.ts`, `log.ts`, `sheets.ts`, `time.ts`, `watch.ts`, `presets.ts`, `templates.ts`, `preferences.ts`, `viewport.ts`.
- Zoneless change detection.
- Routes: `/sigma/:body/:morph`, `/sigma/lens/system`, `/phi/:body/:layer` (`app.routes.ts`); the project and the build log are sheets.
- `src/app/sigma/`: the Σ view (`sigma-page.ts`, `model.ts`, `field.ts`, `rows.ts`, `readout.ts`, `foundation-figure.ts`, `drawing.ts`, `mass-strip.ts`, figures and widgets).
- `src/app/phi/`: the φ view (`phi-page.ts`, `layers.ts`, `setting-control.ts`, `export-tabs.ts`).
- `src/app/map/`: the map editor on OpenLayers (`editor.ts`, `api.ts`, `globe.ts`, `geometry.ts`, `ocean.ts`, `styles.ts`, `video.ts`).
- `src/app/lenses/`: system lenses: Solar system, Matrix, Stellar neighbourhood, Galaxy.
- `src/app/shell/`: the frame: `top-edge.ts` (logo menu, body strip, lenses, Σ/φ switch), sheets (project, log, import, new world, settings, docs), `export-page.ts`, `glyphs.ts` (pictograms).
- `src/app/pages/`: `welcome.ts`, `create-form.ts`, `about.ts`; `src/app/micro/`: `gauge.ts`, `xy-pad.ts`.
- Styles: `design/tokens.json` → generated `tokens.css` (Day as `[data-theme="light"]`, Night as `"dark"`), `src/styles/system.css` (the design system's classes), `stage.css`.
- Docs site: docsify under `public/docs/`, served at `/docs/`, which must 404 on a miss; KaTeX runs in docsify's `doneEach` hook.

### Conventions
- The monorepo's rules apply: plan first, no new dependency without approval, no comments, fail loudly, verify by running.
- Verification is by running the app (Electron under Xvfb over CDP with real mouse events, screenshots), not a test suite.
- Styling only through the design system: generated tokens, `system.css`, `stage.css`.
- Fonts are vendored in `public/fonts/` with their OFL licences (Space Grotesk, Instrument Serif, Plex Mono), not npm dependencies.
- Docs pages are edited in the monorepo's `docs/`, never in `public/docs/`.
- Feedback rounds are named after the desktop minor version they release as, their steps are `-rc.N` pre-releases.

### Releases
- Distribution: a Linux AppImage built with electron-builder (`appId` `at.fabianschober.shamash-desktop`, `productName` `shamash`), server frozen with PyInstaller onedir (`packaging/shamash-server.spec`) together with the `shamash` CLI.
- Packaged layout: `resources/app.asar` (`electron/**`, `package.json`), `resources/web` (`dist/browser`), `resources/server` (the frozen server).
- The app keeps its files (`config.yml`, `shamash.log`, Electron's cache) in `~/.config/shamash-desktop`.
- Tag prefix `desktop-v` (latest tag `desktop-v0.4.2`); tags go to `origin` and `codeberg`.
- AppImages are published as Codeberg releases (desktop-v0.1.0, desktop-v0.3.3).
- Not yet: Windows installer, signing, auto-update, .deb/AUR.

### Where the facts come from
- `desktop/CLAUDE.md`, intro, *The bet, and how it ends*, *Architecture*, *Σ and the new shell*, *Rounds and versions*, *Packaging*, *Style*; `desktop/README.md`; `desktop/package.json`; `desktop/Makefile`; `desktop/electron/main.mjs`; `desktop/scripts/docs.mjs`; the layout of `desktop/src/`; `server/CLAUDE.md`, *Project overview*, *Setup and commands*, *Projects*; `git tag -l 'desktop-v*'`.

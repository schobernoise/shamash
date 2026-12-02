<img src="public/logo.png" alt="shamash" width="240">

# shamash-desktop

shamash's frontend: Electron around an Angular UI, with [shamash-server](../server) as its backend process. The same build is the web frontend the server's image serves (it replaced `server/web` on 2026-11-19).

## Screenshots

Σ, Earth's magnetosphere, and φ, the tectonics layer (desktop):

![Σ · Earth · Magnetosphere](screenshots/desktop-sigma-magnetosphere.png)
![φ · Tectonics](screenshots/desktop-phi-tectonics.png)

Earth's foundation on a tablet and the terrain layer on a phone:

<img src="screenshots/tablet-sigma-foundation.png" alt="Σ · Earth · Foundation, tablet" width="384"> <img src="screenshots/mobile-phi-terrain.png" alt="φ · Terrain, mobile" width="195">

## Building an executable

On Linux with Docker:

```bash
packaging/build-linux.sh   # release/shamash-desktop-<version>-x86_64.AppImage
```

It builds in `ubuntu:22.04` (the AppImage runs on glibc 2.34+), freezes shamash-server with PyInstaller and packs it with the UI through electron-builder. Needs `../../naturedynamics` beside the monorepo, or `NATUREDYNAMICS=/path`. The app keeps its files (`config.yml`, Electron's cache) in `~/.config/shamash-desktop`.

## Running it

Needs `../server/venv` (`make -C ../server venv install`).

```bash
make install                          # npm install
node node_modules/electron/install.js # once: npm 12 skips Electron's binary download
make start                            # build, then launch maximized
```

On Windows, without make or uv: `npm install`, `npm run build`, `npm start` do the same. Create the server's venv with pip, installing core and its siblings editable first and the server without its dependencies, since its pin on a released `shamash-core` would replace the editable one:

```bash
cd ../server
python -m venv venv
venv/Scripts/python -m pip install -e ../../naturedynamics -e ../core -e ../orogen
venv/Scripts/python -m pip install --no-deps -e ".[dev]"
venv/Scripts/python -m pip install fastapi "uvicorn[standard]" "psycopg[binary]" httpx2 black
```

`make dev` serves the UI on `http://localhost:4200` with hot reload, proxying the API to a server on `:8000` (`make -C ../server run`).

The map (F5) opens the map projects under `SHAMASH_PROJECT_ROOT`, e.g. `export SHAMASH_PROJECT_ROOT=~/Dev/shamashtest` in `~/.local_bashrc`. Without it the page says so.

Keys: F2 system · F3 datasheet · F4 project · F5 map · F9 dark/paper · F11 fullscreen · Ctrl+S save world.yml · Ctrl+Q quit. A project is a folder holding `world.yml`; open or start one on F4. In the map: Delete removes the selected feature, Esc restarts a drawing.

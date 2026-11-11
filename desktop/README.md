# shamash-desktop

Experimental fullscreen desktop app for shamash: Electron around an Angular UI, with [shamash-server](../server) as its backend process. The same build is a web frontend when the server serves it.

## Running it

Needs `../server/venv` (`make -C ../server venv install`).

```bash
make install                          # npm install
node node_modules/electron/install.js # once: npm 12 skips Electron's binary download
make start                            # build, then launch fullscreen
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

Keys: F2 system · F3 datasheet · F4 files · F5 map · F9 dark/paper · F11 fullscreen · Ctrl+Q quit. In the map: Delete removes the selected feature, Esc restarts a drawing.

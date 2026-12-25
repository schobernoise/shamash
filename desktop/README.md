<img src="public/logo.png" alt="shamash" width="240">

# shamash-desktop

shamash's frontend: Electron around an Angular UI, with [shamash-server](../server) as its backend process. The same build is the web frontend the server's image serves.

## Screenshots

Click an image for the full size.

<table>
  <tr>
    <td align="center"><a href="screenshots/01_sigma_sol_foundation.png"><img src="screenshots/01_sigma_sol_foundation.png" alt="Σ · Sol · Foundation" width="400"></a><br><sub>Σ · Sol · Foundation</sub></td>
    <td align="center"><a href="screenshots/02_sigma_sol_main-sequence.png"><img src="screenshots/02_sigma_sol_main-sequence.png" alt="Σ · Sol · Main sequence" width="400"></a><br><sub>Σ · Sol · Main sequence</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="screenshots/04_sigma_earth_magnetosphere.png"><img src="screenshots/04_sigma_earth_magnetosphere.png" alt="Σ · Earth · Magnetosphere" width="400"></a><br><sub>Σ · Earth · Magnetosphere</sub></td>
    <td align="center"><a href="screenshots/06_sigma_earth_tectonics.png"><img src="screenshots/06_sigma_earth_tectonics.png" alt="Σ · Earth · Tectonics" width="400"></a><br><sub>Σ · Earth · Tectonics</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="screenshots/09_sigma_earth_plant-colour.png"><img src="screenshots/09_sigma_earth_plant-colour.png" alt="Σ · Earth · Plant colour" width="400"></a><br><sub>Σ · Earth · Plant colour</sub></td>
    <td align="center"><a href="screenshots/12_lens_solar_system.png"><img src="screenshots/12_lens_solar_system.png" alt="Lens · Solar system" width="400"></a><br><sub>Lens · Solar system</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="screenshots/14_lens_stellar_neighbourhood.png"><img src="screenshots/14_lens_stellar_neighbourhood.png" alt="Lens · Stellar neighbourhood" width="400"></a><br><sub>Lens · Stellar neighbourhood</sub></td>
    <td align="center"><a href="screenshots/16_phi_tectonics.png"><img src="screenshots/16_phi_tectonics.png" alt="φ · Tectonics" width="400"></a><br><sub>φ · Tectonics</sub></td>
  </tr>
  <tr>
    <td align="center"><a href="screenshots/18_phi_climate.png"><img src="screenshots/18_phi_climate.png" alt="φ · Climate" width="400"></a><br><sub>φ · Climate</sub></td>
    <td align="center"><a href="screenshots/23_phi_texture.png"><img src="screenshots/23_phi_texture.png" alt="φ · Texture" width="400"></a><br><sub>φ · Texture</sub></td>
  </tr>
</table>

## Building an executable

GitHub Actions builds the installers for Linux, Windows and macOS (`.github/workflows/build-desktop.yml`, on a build-only mirror) and uploads them to the tag's Codeberg release. The same script builds for the system it runs on, with Python 3.14 and Node 24:

```bash
packaging/build.sh   # release/shamash-desktop-<version>-<arch>.{AppImage,exe,dmg}
```

It freezes shamash-server with PyInstaller (naturedynamics from PyPI, every package at the version in `packaging/constraints.txt`), runs the frozen server and CLI once (`packaging/check_server.py`), packs them with the UI through electron-builder and, on Windows, opens the packed app (`packaging/check_app.py`). A check that fails stops the build. The app keeps its files (`config.yml`, Electron's cache) in `~/.config/shamash-desktop`.

## Running it

Needs `../server/venv` (`make -C ../server venv install`).

```bash
make install                          # npm install
node node_modules/electron/install.js # once: npm 12 skips Electron's binary download
make start                            # build, then launch maximized
```

On Windows, without make or uv: `npm install`, `npm run build`, `npm start` do the same (the build needs Git for Windows, whose bash builds the docs). Create the server's venv from a normal terminal with an installed Python (3.12 or newer): a Python that an app from the Microsoft Store or the Claude desktop app put into `%APPDATA%` is visible to that app only, and the venv then fails with "did not find executable at …". Create it with pip, installing core and its siblings editable first and the server without its dependencies, since its pin on a released `shamash-core` would replace the editable one:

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

## Licence

Copyright (C) 2026 Fabian Schober. Free software under the [GNU Affero General Public License, version 3 or later](public/LICENSE.txt).

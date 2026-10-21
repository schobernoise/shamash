# shamash-gui

A small floating window that drives [shamash-core](../shamash-core) while you edit the world in Inkscape, QGIS and Blender.

## Development

```bash
make venv                 # venv/ with editable core, orogen, naturedynamics and this package
make run DIR=~/worlds/ea  # start the window on a folder (default: the current directory)
make dist                 # packaging/build-linux.sh
```

Every page is a module under `src/shamash_gui/pages/`, registered in `PAGES` there. A page takes the main window, builds its widgets, and implements `show_project(project)`, which the window calls whenever the project snapshot (`project.py`) changes. Core runs through `Window.run_job`, one job at a time, off the GUI thread. External programs start through `launchers.py`, which hands them the host's library path rather than the bundle's.

A folder is in one of three states (`Project.state`): empty, a world (`world.yml`, no `map.yml`), or mapped. After every successful job, `run_job` chains a "rebuild layers and QGIS" job (`jobs.rebuild`: `map refresh`, `map qgis`, `build_project.py`) unless the job passes `rebuild=False` (build everything, refresh, map init); Object Manager edits call `world_edited`, which does the same. The log panel shows every record `sh.logger` emits; a line `[i/n] step` (as `build.sh` prints) moves the progress bar, other jobs show it busy. The user-facing guide is `src/shamash_gui/guide.md`, shown on the About page.

## Building the executables

Both builds produce `dist/shamash` (the CLI) and `dist/shamash-gui` (the window), each one file with Python and every dependency inside. They install shamash-core, shamash-orogen and naturedynamics from sibling checkouts, so local changes get built without a release:

```
<workspace>/shamash-core
<workspace>/shamash-orogen
<workspace>/shamash-gui
<workspace>/../naturedynamics
```

**Linux** needs Docker. The build runs in Ubuntu 22.04, so the binaries run on glibc 2.35 and newer (Ubuntu 22.04+, Debian 12+, Fedora 35+):

```bash
packaging/build-linux.sh      # NATUREDYNAMICS=/path overrides its location
```

**Windows** needs [uv](https://docs.astral.sh/uv/) and builds natively:

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build-windows.ps1
# -Core, -Orogen, -NatureDynamics override the checkout paths
```

`packaging/shamash.spec` is the one PyInstaller spec for both. Both executables carry `packaging/shamash.ico` as their icon (Windows shows it on the .exe; it is made from `src/shamash_gui/logo/icon.png`). On Linux the window sets its own icon; for a launcher entry, save a desktop file as `~/.local/share/applications/shamash.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=shamash
Exec=/path/to/shamash-gui
Icon=/path/to/shamash-gui/src/shamash_gui/logo/icon.png
Categories=Graphics;Science;
``` On Windows `shamash-gui.exe` is a windowed program with no console, so the CLI is a separate `shamash.exe`.

The target machine needs nothing but a graphics driver (libGL/libEGL) and fontconfig on Linux, both part of every desktop. The window's font is bundled: 3270 Nerd Font Mono, BSD-3 (`src/shamash_gui/fonts/LICENSE-3270.txt`), a stand-in until the final font is chosen.

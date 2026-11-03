# shamash-gui

## About

This is

## Screenshots

<p>
<a href="images/Screnshot_2026-10-21_22-00.png"><img src="images/Screnshot_2026-10-21_22-00.png" width="15%"></a>
<a href="images/Screnshot_2026-10-21_22-07.png"><img src="images/Screnshot_2026-10-21_22-07.png" width="15%"></a>
<a href="images/Screnshot_2026-10-21_22-09.png"><img src="images/Screnshot_2026-10-21_22-09.png" width="15%"></a>
<a href="images/Screnshot_2026-10-21_22-13.png"><img src="images/Screnshot_2026-10-21_22-13.png" width="15%"></a>
<a href="images/Screnshot_2026-10-21_22-16.png"><img src="images/Screnshot_2026-10-21_22-16.png" width="15%"></a>
<a href="images/Screnshot_2026-10-21_22-25.png"><img src="images/Screnshot_2026-10-21_22-25.png" width="15%"></a>
</p>

<p>
<a href="images/Screnshot_2026-10-21_22-34.png"><img src="images/Screnshot_2026-10-21_22-34.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_22-35.png"><img src="images/Screnshot_2026-10-21_22-35.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_22-35_1.png"><img src="images/Screnshot_2026-10-21_22-35_1.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_22-37.png"><img src="images/Screnshot_2026-10-21_22-37.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_22-55.png"><img src="images/Screnshot_2026-10-21_22-55.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_22-56.png"><img src="images/Screnshot_2026-10-21_22-56.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_22-56_1.png"><img src="images/Screnshot_2026-10-21_22-56_1.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_22-56_2.png"><img src="images/Screnshot_2026-10-21_22-56_2.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_22-57.png"><img src="images/Screnshot_2026-10-21_22-57.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_22-57_1.png"><img src="images/Screnshot_2026-10-21_22-57_1.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_22-58.png"><img src="images/Screnshot_2026-10-21_22-58.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_22-59.png"><img src="images/Screnshot_2026-10-21_22-59.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_23-00.png"><img src="images/Screnshot_2026-10-21_23-00.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_23-01.png"><img src="images/Screnshot_2026-10-21_23-01.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_23-02.png"><img src="images/Screnshot_2026-10-21_23-02.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_23-05.png"><img src="images/Screnshot_2026-10-21_23-05.png" width="32%"></a>
<a href="images/Screnshot_2026-10-21_23-05_1.png"><img src="images/Screnshot_2026-10-21_23-05_1.png" width="32%"></a>
</p>

## Development

```bash
make venv                 # venv/ with editable core, orogen, naturedynamics and this package
make run DIR=~/worlds/ea  # start the window on a folder (default: the current directory)
make dist                 # packaging/build-linux.sh
```

Every page is a module under `src/shamash_gui/pages/`, registered in `PAGES` there. A page takes the main window, builds its widgets, and implements `show_project(project)`, which the window calls whenever the project snapshot (`project.py`) changes. Core runs through `Window.run_job`, one job at a time, off the GUI thread. External programs start through `launchers.py`, which hands them the host's library path rather than the bundle's.

A folder is in one of three states (`Project.state`): empty, a world (`world.yml`, no `map.yml`), or mapped. After every successful job, `run_job` chains the layer build (`jobs.build` with core's `sh.services.build.LAYERS`: refresh, the Inkscape export of changed maps, georeferencing, the QGIS projects, the Blender scene) unless the job passes `rebuild=False` (build everything, map init); Object Manager edits call `world_edited`, which does the same, and so does a map.svg or world.yml saved outside the window (the watcher, against `Window.snapshot()`). Build everything is core's whole `BuildService` in a job: no bash. The log panel shows every record `sh.logger` emits; a line `[i/n] step` (as the build logs) moves the progress bar, other jobs show it busy. The user-facing guide is `src/shamash_gui/guide.md`, shown on the About page.

## Building the executables

Both builds produce `dist/shamash` (the CLI) and `dist/shamash-gui` (the window), each one file with Python and every dependency inside. They install shamash-core, shamash-orogen and naturedynamics from the checkout, so local changes get built without a release:

```
<shamash>/core
<shamash>/orogen
<shamash>/gui
<shamash>/../naturedynamics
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

````ini
[Desktop Entry]
Type=Application
Name=shamash
Exec=/path/to/shamash-gui
Icon=/path/to/shamash-gui/src/shamash_gui/logo/icon.png
Categories=Graphics;Science;
``` On Windows `shamash-gui.exe` is a windowed program with no console, so the CLI is a separate `shamash.exe`.

The target machine needs nothing but a graphics driver (libGL/libEGL) and fontconfig on Linux, both part of every desktop, plus the system's CA certificates (`ca-certificates`) for updating.

## Self-update

The executables replace themselves with the latest release of [schobernoise/shamash](https://codeberg.org/schobernoise/shamash/releases): `shamash self-update` (`--check` only reports), or **check for updates** on the GUI's About page. Both download `shamash` and `shamash-gui` (whichever sit in the folder) under the release's asset names, check each against its `<asset>.sha256` and only then replace them, keeping their names on disk. A copy under `/usr`, one in a folder that is not writable, and one run from Python are refused. `SHAMASH_RELEASES` points the updater at another release URL, e.g. a local `python -m http.server` serving a `latest.json` in Forgejo's shape, to try a release before publishing it.

For a release, `make release-assets` (on Windows `build\venv\Scripts\python.exe packaging\release_assets.py`) copies `dist/` to `dist/release/` under the asset names with a `.sha256` beside each; attach all of them. The window's font is bundled: 3270 Nerd Font Mono, BSD-3 (`src/shamash_gui/fonts/LICENSE-3270.txt`), a stand-in until the final font is chosen.
````

# CLAUDE.md

shamash-gui: a small, fixed-size (450×800), frameless, always-on-top window that drives shamash-core while Fabian edits a world in Inkscape, QGIS and Blender. It ships as one executable per OS (PyInstaller onefile): `shamash-gui` (the window) and `shamash` (the CLI, which the projects' `build.sh` calls). Linux is built and verified. **Windows is next: see "Windows build" below.**

This file is the handoff from the sessions that built it (2026-10-18 to 2026-10-19). The other repos' CLAUDE.md files hold their own reasoning:

- `../shamash-core/CLAUDE.md`: engine, CLI, map projects
- `../shamash-orogen/CLAUDE.md`: terrain, climate, hydrology, erosion, deserts, settlements, networks, lights
- `../../naturedynamics`: physics formulas

## How Fabian works (keep to these)

- **Plan first, ask before editing** anything non-trivial. Never commit, push, tag, publish or create branches without asking; git history is his.
- **No new dependency** without his approval.
- **No drive-by changes.** Run `black` only on the files you edited, never on a directory: shamash-core has files that are not black-clean (`core/config.py`, `models/stellar/star.py`, `models/planetary/biosphere.py`). A directory-wide black once reformatted them and they had to be restored.
- **No comments and no docstrings** in core and orogen code, only source citations at the point of use. Reasoning goes into the repos' CLAUDE.md. The GUI follows the same style.
- **Fail loudly.** No swallowed errors.
- **Verify by running real input and looking at the output**:
  - offscreen GUI drives (`QT_QPA_PLATFORM=offscreen`, click buttons in a script, `window.grab()` screenshots)
  - frozen-binary runs
  - renders
  
  Core's tests are mutation-probed: break a line, check that a named test fails, restore. Run probes with `PYTHONDONTWRITEBYTECODE=1`, or a same-size mutation leaves a matching `.pyc`.
- **Cite sources** for every algorithm, and check DOIs before writing them. Two remembered DOIs turned out wrong.
- **Containers:** Docker, never Podman.
- **Teaching:** name the techniques used. He keeps a log in his Obsidian vault (`~/Vaults/Notes/notizen/Konzepte aus Claude Sessions.md`, Linux machine): `### date · project · topic`, then techniques, then a Sources list.

## Layout

```
src/shamash_gui/
  app.py        main(): font, style.qss, window icon, LogRelay (logging → Qt signal), frozen CLI path
  window.py     Window: frameless title bar (drag via startSystemMove, _ and × buttons), page stack,
                log panel (LogView + progress bar), run_job / job_over / rebuild / world_edited
  project.py    Project snapshot: state empty | world | mapped, stale reasons, ProjectWatcher
  jobs.py       Job (QThread), in_project, run_streamed (+ relog of CLI records), rebuild
  launchers.py  host_environment (LD_LIBRARY_PATH restored when frozen), find (Windows install
                globs), qgis_python (QGIS_PYTHON, python-qgis.bat, or the first python3 that
                imports qgis.core), launch, open_with_system
  widgets.py    LogView, SettingsForm (+ SLIDER_SPANS sliders), scrolled(), BodyChooser, refill
  forms.py      EntityForm (Object Manager fields)
  edits.py      world-file edits through core's EditService/CreateService/WorldFile
  pages/        one module per page, registered in pages/__init__.py PAGES and MENU
  guide.md      user guide + sources, shown on the About page
  icons/        one game-icons.net SVG per menu page (icons/<page>.svg) + CREDITS.md
  logo/         logo-black.svg (title bar), logo-yellow.svg (About), icon.png (window/exe)
  style.qss     the whole theme
packaging/      shamash.spec (one spec, both OSes), build-linux.sh (Docker ubuntu:22.04),
                build-in-container.sh, Dockerfile, build-windows.ps1, shamash.ico
```

A page is a QWidget taking the main window, implementing `show_project(project)`, which the window calls whenever the project snapshot changes.

- **Jobs:** core runs through `Window.run_job(description, action, then=None, rebuild=True)`, one job at a time, off the GUI thread. After a successful job on a mapped project the window chains `jobs.rebuild`: `map refresh`, then `map qgis`, then `build_project.py --overwrite` through QGIS's Python. A job opts out with `rebuild=False` (build everything, refresh, map init). Object Manager edits call `world_edited()`, which reloads the project, then rebuilds.
- **Log and progress:** everything `sh.logger` emits lands in the log panel. A log line `[i/n] step`, as `build.sh` prints, moves the progress bar; other jobs show a busy bar and elapsed seconds.

## Decisions (all approved by Fabian)

- **Stack:** Python + **PySide6** (LGPL; PyQt6 rejected as GPL) + **PyInstaller onefile** per OS.
  - Linux is built in Docker `ubuntu:22.04`: PySide6 wheels are manylinux_2_34, so glibc 2.34+ hosts.
  - The spec drops `platformthemes/libqgtk3` and leaves libGL/libEGL/fontconfig/freetype to the host.
  - External programs get `LD_LIBRARY_PATH` restored from `LD_LIBRARY_PATH_ORIG`, or QGIS loads the bundled libstdc++ and fails.
- **The GUI never computes physics.** Everything goes through shamash-core, and new algorithms go into shamash-orogen.
- **World edits:** text-patched through core's `WorldFile` (ruamel.yaml positions), so hand-written world files keep their layout.
- **Project story (2026-10-19), world first, map later:**
  1. New world: empty (the default) / sample Earth / existing file, each written as `world.yml` in the folder
  2. Object Manager
  3. Map a body (planets and moons only), via `map init` beside the world file
  4. Generate World Map (`build.sh`)
  5. The pipeline pages
- **Menu order:** Generate World Map, Object Manager, Simulate Tectonics, Shape Topography (terrain only), Simulate Climate Zones, Erosion, Rivers & Deserts (erosion needs the climate), Draw Networks, Plant Colour, About. Add Object is a sub-page of the Object Manager.
- **`setup.sh` was renamed `build.sh`** in core. Refresh deletes an old `setup.sh` that shamash wrote.
- **Theme:** Fabian's reference image "BRT Satellite Broadcast System" (2026-10-19).
  - Colours: black `#000000`, yellow `#f2c318`, dim `#8a7414`, olive `#2b2710`/`#14120a`, disabled `#5c5220`.
  - 3 px yellow panel borders; headings as yellow strips with black text; the IBM 3270 font (bundled, its licence beside it).
  - Mockups are on the Linux machine under `~/Nextcloud/projekte/350 shamash/`.
- **Menu icons** from game-icons.net (CC BY 3.0, recoloured, credited in `icons/CREDITS.md` and on About). The site serves only stock colours; fetch `https://game-icons.net/icons/000000/transparent/1x1/{author}/{name}.svg` and replace `fill="#000"`.
- **Sliders** only where a typical range makes sense (`SLIDER_SPANS`, log-scaled for spans over two decades). The number field stays the source of truth, and core does the validation.
- **No external reload:** a running Inkscape, QGIS or Blender cannot be told to reload a file (Inkscape 1.4 has no revert action). The home card shows "↻ reopen" for a program the GUI started that was rebuilt since. The GUI never kills it, since that could lose edits.

## Status on 2026-10-19

Milestones M1–M7 of the process diagram are built:
- project controls
- the pipeline pages
- world editing
- the climate lock
- hydrology, erosion, AOI and sand seas
- cities, roads, sea lanes, objects and night lights
- look and feel

Verified on Linux:
- core 271 tests, with every new algorithm mutation-probed
- an offscreen drive of the whole story, from an empty folder to a built QGIS project and Blender scene in 35 s
- frozen binaries on Arch and Ubuntu 22.04

Everything was committed on 2026-10-19 in shamash-core, shamash-orogen, shamash-gui and naturedynamics, on `main`. `git status` / `git log origin/main..` shows whether a repo has been pushed since.

## Open

1. **Windows build and test** (next): see below.
2. **Releases.** PyPI has naturedynamics 1.3, orogen 0.2.0 and core 2026.5.1; everything since is unreleased. Planned order: naturedynamics 1.4, then orogen 0.3, then core 2026.6.0, bumping core's pins (`naturedynamics>=1.3`, `shamash-orogen>=0.2`) in the release commit, since core now needs the new orogen modules. Ask before every tag, push and publish. Core's CLAUDE.md has the release procedure (codeberg receives tagged releases only).
3. **Interactive test on Fabian's i3 desktop:** frameless window dragging (startSystemMove) and always-on-top. Minimise does nothing under i3, which has no iconify.
4. **Known rough edges:**
   - Climate page lock rows clip their unit ("ASol") under the scrollbar.
   - Every sand-sea dune comes out transverse: climate.py's winds have one direction per circulation cell.
   - Earth's city placement is only as right as the modelled climate: India is empty (no monsoon) and the wet tropics are over-settled.
   - orogen's `plates.cell_boxes` still builds inexact edges (rescued by `make_valid`), left alone so generated plates don't change.
   - Generated-plate open points are in core's CLAUDE.md.

## Windows build

Prerequisites on the Windows box:
- [uv](https://docs.astral.sh/uv/)
- Git for Windows: its bash runs `build.sh` and `export.sh`
- Inkscape, QGIS and Blender in their default install folders (`launchers.WINDOWS_INSTALLS` globs them; `QGIS_PYTHON` and `BLENDER` override)
- the checkouts as siblings: `<ws>/shamash-core`, `<ws>/shamash-orogen`, `<ws>/shamash-gui`, `<ws>/../naturedynamics`

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build-windows.ps1
```

It builds a fresh `build\venv` (Python 3.14 via uv), installs the four checkouts non-editable (naturedynamics' editable finder hides it from PyInstaller) and writes `dist\shamash.exe` and `dist\shamash-gui.exe`.

The script has only been parse-checked (pwsh in a container) and never run on Windows. Expect first-run fixes:
- paths
- `--add-data` separators: the spec uses `os.path.join` and `SPECPATH`
- the `.ico`: `packaging/shamash.ico`, passed as `EXE(icon=…)`

Then check, in this order, and look at the output rather than assuming:

1. `dist\shamash.exe --version`, then the world-first story by CLI:
   - `shamash.exe new world.yml --empty`
   - `shamash.exe create Star --id sun --set mass=1:MSol --set current_age=4.6:Gyr -w world.yml -y`
   - add a planet the same way, or use the GUI
   - `shamash.exe map init <planet> . -w world.yml`
2. **`dist\shamash-gui.exe`:**
   - The window icon and the `.exe` icon show the logo.
   - The title bar drags the window.
   - The fonts and icons render.
3. **The GUI story on an empty folder:**
   - new world, Object Manager (a star, a planet, an atmosphere), map a body
   - Generate World Map: `build.sh` through Git's bash, and QGIS's Python found (`python-qgis.bat`)
   - Draw Networks, and its automatic rebuild of the QGIS projects
4. **Opening QGIS, Inkscape and Blender from the home cards.** The `LD_LIBRARY_PATH` restore is Linux-only. On Windows, check that the programs start with their own DLLs.

Core's CLAUDE.md "On Windows" section has earlier Windows findings:
- `unittest discover` instead of `make`
- `as_posix()` paths in tests
- `sqlite3` connections need an explicit close or Windows can't delete the file

Record what you find here and in core's CLAUDE.md.

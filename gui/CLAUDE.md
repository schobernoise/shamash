# CLAUDE.md

shamash-gui: a small, fixed-size (450×800), frameless, always-on-top window that drives shamash-core while Fabian edits a world in Inkscape, QGIS and Blender. It ships as one executable per OS (PyInstaller onefile): `shamash-gui` (the window) and `shamash` (the CLI, which the projects' `build.sh` calls). Linux and Windows are built and verified. **0.1.0 is released for Linux and Windows (2026-10-20), 0.2.0 for Linux (2026-11-02): see Open 2.**

This file is the handoff from the sessions that built and released it (2026-10-18 to 2026-10-20). The other packages' CLAUDE.md files, in the same monorepo since 2026-10-21, hold their own reasoning:

- `../core/CLAUDE.md`: engine, CLI, map projects
- `../orogen/CLAUDE.md`: terrain, climate, hydrology, erosion, deserts, settlements, networks, lights
- `../server/CLAUDE.md`: the HTTP API and, since 2026-10-20, the browser UI in its `web/` (shamash-web merged in with its history; one image serves both; the shamash-web repos are deleted)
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
  update.py     self-update from the Codeberg release (stdlib only, no Qt); `shamash self-update`
  pages/        one module per page, registered in pages/__init__.py PAGES and MENU
  guide.md      user guide + sources, shown on the About page
  icons/        one game-icons.net SVG per menu page (icons/<page>.svg) + CREDITS.md
  logo/         logo-black.svg (title bar), logo-yellow.svg (About), icon.png (window/exe)
  style.qss     the whole theme
packaging/      shamash.spec (one spec, both OSes), build-linux.sh (Docker ubuntu:22.04),
                build-in-container.sh, Dockerfile, build-windows.ps1, shamash.ico,
                entry_cli.py / entry_gui.py, release_assets.py (asset names + .sha256)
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
- **A run button saves its form first** (2026-10-22). `SettingsForm.commit()` writes what is on screen and returns the changed keys, or `None` when core refused them (logged), and the job then does not start. Before, a duration slid but not saved left erosion at 0, and "erode" ran as an INFO line with nothing added. Every page's button that runs a service reading its form calls it after its confirmation; "save … settings" stays for saving without running. Verified offscreen on a copy of ea-test.
- **Licences (2026-10-20):** MIT (`LICENSE`), with `THIRD_PARTY.md` for what the executables bundle and `licenses/` for the texts no wheel ships: LGPL-3.0 and GPL-3.0 (PySide6's wheels carry none; LGPL-3 is a set of permissions on top of GPL-3, so both ship) and ICU 73's, from gnu.org and unicode-org's `release-73-2` tag. The spec bundles all three. After PyInstaller, both build scripts copy them into `dist/` and run `packaging/collect_licences.py`, which copies every runtime distribution's licence files out of its `.dist-info` into `dist/licenses/python/` and exits with an error naming any without one, except PySide6 and shiboken6 (covered by `THIRD_PARTY.md`); it found that shamash-orogen had no LICENSE file. On Linux, `build-in-container.sh` also asks `dpkg -S` which Ubuntu package owns each top-level `.so` in the two executables and copies that package's `/usr/share/doc/<pkg>/copyright` into `dist/licenses/ubuntu/`: PyInstaller pulls about 60 system libraries out of the build image (glib, systemd, libgcrypt, dbus, xcb, libstdc++, ...). Libraries no package owns (Qt's, numpy's, GEOS, libpython) are printed and covered by `THIRD_PARTY.md`.
- **Self-update (2026-10-21).** Decided with Fabian: the GUI checks only when asked (About page, "check for updates"), never at start, and the CLI verb is `shamash self-update [--check]`.
  - **It lives here, not in core**: core may not know about the packages around it, and only the executables can replace themselves. `packaging/entry_cli.py` takes `self-update` before core's `main` sees the arguments, so the verb is not in core's `--help`. The version compared is `shamash-gui`'s, which both executables carry (`copy_metadata` in the spec's shared DATAS) and which the plain `v*` tag names.
  - **Flow**: `latest()` reads the **release list** of `schobernoise/shamash` and takes the highest version among the plain `v*` tags (`EXECUTABLE_TAG`, `^v\d+(\.\d+)*$`), skipping drafts and prereleases; `SHAMASH_RELEASES` overrides the URL, for trying a release from a local server, and the document there is the same JSON array the API returns. A 404, or a list with no `v*` release in it, is "no release published yet". **It read `releases/latest` until 2026-10-31**, which was fine only while the repo had no releases at all: publishing `samples-v1` that morning made the newest release a data release, and `shamash self-update --check` died with `ValueError: invalid literal for int() with base 10: 'samples-v1'` (the GUI's About button survived it, since `Job.run` catches and logs). Every other tag prefix the monorepo uses — `core-v`, `orogen-v`, `server-v`, `web-v`, `samples-v` — would have done the same, so the fix is to filter by the convention rather than to trust "latest". The list is one page of 50; a `v*` release further back than that reads as none published. `targets(running)` is the running executable plus the other one beside it under its plain name: files keep their names on disk, since the GUI finds its CLI as `shamash[.exe]`. Everything is downloaded to `<file>.new` and checked against `<asset>.sha256` **before anything is replaced**, so a failure never leaves a mismatched pair; a failure removes every `.new`. Linux replaces with `os.replace` (the running binary keeps its inode); Windows cannot overwrite a running `.exe`, so it renames it to `.old` first and `remove_leftovers()` deletes the `.old` at the next start of either entry point, leaving one that is still in use (a `PermissionError`: an older instance still running) for the start after.
  - **Refusals**: not frozen (update with git or uv), under `/usr` (a package manager's; the AUR and .deb packages to come), a folder that is not writable, no asset for this OS and machine, a checksum that does not match. One `.sha256` per asset rather than one `SHA256SUMS`, because Linux and Windows are built on different machines. The checksum is on the same server as the binary: it catches a broken download, not a compromised account (a signature would, at the cost of a new tool).
  - **`remove_leftovers` runs only on Windows and only for an `.old` that exists.** Called unconditionally, `unlink(missing_ok=True)` on a read-only folder raises EROFS even for a missing file, and the executable died at start (found in Docker with the binaries on a read-only mount).
  - **TLS**: uv's Python looks for `/etc/ssl/cert.pem` and `/etc/ssl/certs`. Checked live against Codeberg in ubuntu:22.04, debian:12, fedora:43 and archlinux: all work once `ca-certificates` is installed, which bare Ubuntu and Debian images lack and every desktop has. `SSL_CERT_FILE` overrides.
  - **Verified 2026-10-21 on Linux** against a fake v9.9.9 served by `python -m http.server`: both files replaced (new inodes, mode kept, checksums equal the release's) and the replaced CLI runs; a wrong `.sha256`, a read-only folder, a release missing one asset and a run from Python each refused with both files byte-identical and no `.new` left; `/usr/bin` refused in all four containers. The About page driven offscreen: check, "update to 9.9.9", both replaced, "restart shamash-gui to use 9.9.9". **Verified 2026-11-02 on Windows 11** with the 0.2.0 `.exe` files against a fake v0.2.1 (and `samples-v1`, `v0.2.0`) served by `python -m http.server`: `self-update` from a copy of both replaced both while `shamash.exe` was running and left `shamash.exe.old` and `shamash-gui.exe.old`; the next start of `shamash-gui.exe` removed both, and the replaced CLI runs.
- **Size (2026-10-30).** `shamash-gui` 100.2 -> 74.8 MB, `shamash` 56.8 -> 35.9 MB, measured against the 2026-10-22 build. Every step was checked by rebuilding in the container and running the binaries, not by reading the spec.
  - **The sample rasters left the executables** (18.4 MB of each, the single biggest item): core fetches them now, see core's CLAUDE.md *Sample data*. Published on 2026-10-31 as the `samples-v1` release of `schobernoise/shamash` (Codeberg release 13323728), built by `core/scripts/pack_sample_data.sh`; a frozen CLI with a cold cache downloads and unpacks them in about a minute.
  - **The bundled font is subset** to the ranges the interface uses: 2.742 -> 0.139 MB, 13 170 -> 1341 glyphs, by `pyftsubset` (fontTools, already in the venv) over Latin-1/Ext-A/Ext-B/IPA/combining, Greek, Cyrillic, punctuation, super- and subscripts, currency, letterlike, number forms, arrows, math operators, misc technical, box drawing, block elements, geometric shapes, misc symbols, dingbats, ligatures, U+FEFF and U+FFFD. Regenerate with that command after changing the font; the ranges are deliberately wider than what is used today, because a character outside them silently falls back. Checked by rendering every character the three packages contain with the old and the new font in separate processes and comparing pixels: identical except `¹²³⁴`, which differ by a few antialiased pixels (subsetting rebuilds their composite outlines) and look the same at 10 pt and 36 pt. The 3270 licence is BSD-3-Clause, which permits the modification; `THIRD_PARTY.md` says the font is subset.
  - **`↻ ◐ ◌ ☉ ☾ ⁰⁶⁷⁹⁺⁻₂` are not in the font** and never were — the home card's "↻ reopen" and the status marks come from a system fallback today, so they do not match the rest of the interface and are missing on a bare system. The subset changed nothing about this. Still open: either use glyphs 3270 has, or `pyftmerge` them in from a symbol font (which adds a licence).
  - **The spec drops** all 99 Qt translations (2.01 MB; Qt's own standard dialogs read English, which the app is anyway), the dead platform plugins (linuxfb, vnc, vkkhrdisplay, minimal, minimalegl, eglfs and its device integrations), evdev and TUIO input, the IBus input context, and the tiff/webp/icns/tga/wbmp image formats. Dropping `libqvnc` and `libqtuiotouch` is what lets `libQt6Network.so.6` go: they are its only bundled consumers (`readelf -d` over everything bundled). **Kept on purpose**: wayland (a Wayland session would otherwise fall back or fail), offscreen (the verification path), compose (dead keys, `ö`), xcb and all its support libraries, jpeg/gif/ico, and `libQt6DBus` — `libQt6Gui` needs it.
  - **`DATAS` is split.** `GUI_DATAS` (fonts, logo, icons, `guide.md`, `style.qss`) goes only into `shamash-gui`; the CLI was carrying all of it.
  - **Stripping is `build-in-container.sh`'s job, not PyInstaller's.** `EXE(strip=True)` **corrupts numpy's OpenBLAS**: the last `LOAD` segment comes out with its file offset no longer congruent to its virtual address mod the page size and its size zeroed, and every run dies with `ELF load command address/offset not page-aligned` from `import numpy`. PyInstaller runs a bare `strip` on Linux and then does its own ELF post-processing; the two together produce a file that differs from a plain `strip`'s output and does not load. `strip_libraries` therefore runs `strip --strip-unneeded` over the venv **before** PyInstaller sees it, where PyInstaller then ships the files byte-identical (checked). It skips `*.libs/` — Ubuntu 22.04's binutils corrupts the auditwheel-vendored libraries there (OpenBLAS, GEOS) the same way, while Arch's newer one does not, so this only ever reproduces inside the build image. It ends with an import of everything that matters, so a future binutils that breaks something else fails the build instead of shipping.

- **Four fixes (2026-10-31), each found by reading the code and reproduced before being fixed.**
  - **A failed `generate plate layout` no longer costs you the drawing.** The reordering is in core (`_generate_body`); the page's dialog text is unchanged, and the state line now stays `drawn ✓` when a generation fails.
  - **`◐ world changed` now clears.** It used to ask whether world.yml was newer than build.sh, which core deliberately does not rewrite when its text is unchanged — so once set, the marker stayed through every rebuild. `Project.stale` compares `map.yml`'s `refreshed.world` with the digest of world.yml instead (core writes the record; see core's CLAUDE.md). `Project.build_script` went with it. Driven offscreen on a project built and refreshed by one interpreter: the old code keeps the marker after the rebuild, the new code drops it. Mixing two interpreters hides the bug, because build.sh's `SHAMASH=(...)` line then really does change and the file is rewritten.
  - **The Add page opens on `Star`.** Its type combo follows `sh.models.ENTITY_TYPES`' own order — Star, Planet, Orbit, Moon, Atmosphere, Biosphere, Magnetosphere, Tectonics, the hierarchy order — instead of `sorted()`. The alphabetically first type is `Atmosphere`, which cannot be created on an empty world at all, where `Star` is the only type with any legal parent. Do not sort that combo again.
  - **`add child…` preselects the parent.** It could not before: `preset` set the parent on a combo filled for whatever type happened to be selected, and `QComboBox.setCurrentText` is a silent no-op for an item that is not in the list. `preset(parent)` now picks the type with `child_type` first, refills, then sets the parent, and returns whether it managed; `ObjectsPage.add_child` stays on the page and logs an error when nothing can hang off the selection. `child_type` skips `Orbit` unless it is the only fit, because `CreateService._orbit_for` makes the orbit when you create a Planet or a Moon. Star → Planet, Planet → Moon, Moon → Orbit, and an Atmosphere, Tectonics or Orbit → the error.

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

1. **Windows rough edges** left over are under *Windows build* as Open, and in core's CLAUDE.md "On Windows". Releasing the Windows executables, as done for 0.1.0 on 2026-10-20 and 0.2.0 on 2026-11-02:
   - Pull all four checkouts and check that they stand at the release state: `git log --oneline <tag>..main` and `git diff --stat <tag>..main` show only documentation and licence commits.
   - `powershell -ExecutionPolicy Bypass -File packaging\build-windows.ps1` (see *Windows build* below). It also writes `dist\LICENSE`, `dist\THIRD_PARTY.md` and `dist\licenses\` (the Python packages' licence files; `collect_licences.py` stops naming any package without one). Run the checklist's quick checks on the new `.exe` files: the first log line names the released core, the CLI story runs, the window opens, the `.exe` icon shows the logo.
   - Zip `dist\LICENSE`, `dist\THIRD_PARTY.md` and `dist\licenses` as `shamash-gui-<version>-windows-licenses.zip` with Python's `zipfile`, adding each file under its `as_posix()` path relative to `dist`. **Not `Compress-Archive`**: Windows PowerShell 5.1 writes the entry names with backslashes (`licenses\python\…`), which unzip on Linux and macOS turns into single files named with backslashes.
   - `build\venv\Scripts\python.exe packaging\release_assets.py` writes `dist\release\` with both `.exe` files under their asset names and a `.sha256` beside each (Linux: `make release-assets`). Self-update reads exactly these names, so attach them unchanged.
   - Attach five files to both releases, as `shamash-gui-<version>-windows-x86_64.exe`, `shamash-<version>-windows-x86_64.exe`, their two `.sha256` files and the licence zip. Both forges take `POST /api/v1/repos/schobernoise/shamash/releases/<id>/assets?name=<name>` (`shamash-gui` up to 0.1.0, before the monorepo) with the file as the multipart field `attachment` and the header `Authorization: token <token>`. The tokens are `FORGEJO_API_TOKEN` and `CODEBERG_API_TOKEN`: on Linux in `~/.local_bashrc`, on Windows in the environment (`C:\Users\fabian\Dev\.env`, sourced with `set -a` in Git Bash, was gone on 2026-11-02; never print the token). Since the monorepo, the executables' release is on Codeberg only (0.2.0: release id 13369097); Forgejo has no 0.2.0 release. Compare each answer's `size` with the file's, download the public Codeberg copies and compare checksums, then edit the notes' Windows line (`PATCH .../releases/<id>` with a new `body`).
2. **Releases.** naturedynamics 1.4 (2026-10-20), shamash-orogen 0.4.0 and shamash-core 2026.8.0 (both 2026-11-02) are on PyPI; the executables' pin is `shamash-core>=2026.8.0`, for the climate page's six tuning sliders. **0.2.0** (2026-11-02) is the first executables release of the monorepo, tag `v0.2.0` with the release on `schobernoise/shamash` (where self-update looks), first with the Linux files: `shamash-gui-0.2.0-linux-x86_64`, `shamash-0.2.0-linux-x86_64`, their `.sha256` files and `shamash-gui-0.2.0-linux-licenses.zip` (built with Python's `zipfile` from `dist/`). Built in the container from the release state; the frozen CLI reports core 2026.8.0, ran the seed world, `map init` with a cold sample cache, plates, tectonics, terrain and a climate with `dry_damping` set, and `self-update --check` against a local fake release list holding `samples-v1` and `v0.2.0` reads "0.2.0 is the latest release". **Windows 0.2.0** was built on Windows 11 on 2026-11-02 from the tag, with naturedynamics at v1.4 (`shamash.exe` 28.5 MB, `shamash-gui.exe` 57.5 MB): the CLI reports core 2026.8.0 and ran the checklist's story through `map init`, `self-update --check` against Codeberg reads "0.2.0 is the latest release", and the window and `.exe` icon show the logo. `shamash-gui-0.2.0-windows-x86_64.exe`, `shamash-0.2.0-windows-x86_64.exe`, their `.sha256` files and `shamash-gui-0.2.0-windows-licenses.zip` are attached to the Codeberg release, each public download checked against the local checksum, and the notes' Windows line says so. uv was missing on the Windows box that day; `pip install uv` put it in the user site, which is not on PATH. The GUI is not on PyPI: shamash-gui 0.1.0 is a tag on origin and Codeberg and a release on both (Forgejo: https://dev.fs.or.at/schobernoise/shamash-gui/releases/tag/v0.1.0, Codeberg: https://codeberg.org/schobernoise/shamash-gui/releases/tag/v0.1.0), with `shamash-gui-0.1.0-linux-x86_64`, `shamash-0.1.0-linux-x86_64` and `shamash-gui-0.1.0-linux-licenses.zip` attached, and since the evening of 2026-10-20 `shamash-gui-0.1.0-windows-x86_64.exe`, `shamash-0.1.0-windows-x86_64.exe` and `shamash-gui-0.1.0-windows-licenses.zip`. The Windows files were built on Windows 11 from the release state (the checkouts differed from the tags only in CLAUDE.md, README.md and orogen's LICENSE). Every Codeberg download was checked against the local checksum. Forgejo is release id 30, Codeberg release id 13037519. The `codeberg` remote (`ssh://git@codeberg.org/schobernoise/shamash-gui.git`) follows core's convention: it receives tagged releases only. Codeberg repos are created with the Releases unit off; it was switched on for shamash-gui (`PATCH /repos/...` with `has_releases: true`) and is still off for shamash-core. Forgejo's ssh is git only ("Forgejo does not provide shell access"), so releases go through the API. Ask before every tag, push and publish.
3. **Interactive test on Fabian's i3 desktop:** frameless window dragging (startSystemMove) and always-on-top. Minimise does nothing under i3, which has no iconify.
4. **Known rough edges:**
   - Every sand-sea dune comes out transverse, because climate.py gives each place one wind direction all year. Reading the twelve monthly winds over each erg's cells instead of the 5 deg arrow layer changed nothing (measured 2026-11-02, orogen's CLAUDE.md), so the fix belongs in the climate's winds, not in `deserts.drift`.
   - Earth's city placement is only as right as the modelled climate: India is empty (no monsoon) and the wet tropics are over-settled.
   - Generated-plate open points are in core's CLAUDE.md.
   - **No roads on a sample Earth (seen 2026-11-02, not investigated).** The seed world's `map init earth`, `map set tectonics.resolution=4 terrain.resolution=1`, then `map plates`, `tectonics`, `terrain`, `climate`, `hydrology`, `deserts`, `networks` with every other setting at its default: networks placed all 100 cities (48 ports, the largest 1 000 000, suitability at 0.25°) but networks.json reads 0 highways, 0 roads, 0 tracks, 70 sea lanes, 0 river routes and 54 cities unconnected. Cities on land with no road between any two of them looks wrong, but the 1° terrain (instead of 0.1°) is a suspect, and this has not been compared with a run at the default resolution. Start there.
   - **Deleting a mapped body breaks every refresh (seen 2026-11-02, not fixed).** The Object Manager deleted `moon_1` from a copy of maunakea, whose map.yml lists it as a body; the rebuild that follows every world edit then died in `CartographyService.refresh` → `_ground_tracks` → `god.summons('moon_1')` with `EntityDoesNotExistError`, and so will every refresh and build until the body is taken out of map.yml by hand. Both the delete and the rebuild behaved this way before the UI work. Either delete should refuse (or offer to unmap) a mapped body, or refresh should drop or report bodies the world no longer has.
5. **UI refactoring, drafted with Fabian on 2026-11-02, not started.** The trigger: a new world built with "build everything" came out empty because nothing said that plates come first (fixed in f1788a1 with a warning and a guide step). The 0.2.0 flow has seven modal dialogs (folder picker, world-file picker, one per create question, delete, generate plates, build everything, "Inkscape is open"), shows numbers only as text (the Object Manager's computed values are a plain-text block), and makes results visible only in Inkscape, QGIS and Blender. Fabian's direction: no extra dialog windows, the numbers visualised, a creation wizard for an empty world, the Object Manager kept for editing. Style references: function-key bars along the bottom, vertical bar gauges with a marker and red readouts when out of range, forms with inverted input boxes on black and tree connectors grouping required and optional fields. Phases, each verified offscreen on a copy of a real project:
   0. **Pipeline state — built 2026-11-02.** `pipeline.py`: `STEPS` in build order (tectonics, terrain, climate, erosion, hydrology, deserts, networks, export, qgis, blender), each with core's `missing` and `output` (core's CLAUDE.md, *Step tests*), the earlier outputs it reads and, for erosion, an `off` test. `body_states(project, body_id)` loads the world in a `god.scope()` (climate's test needs it) and gives each step **blocked** (core's reason), **ready**, **built**, **stale** (an input is newer, or an input step is stale: staleness passes down) or **off**; `None` while the world does not load. `waiting` and `stale_note` word it for the pages: topography, climate, rivers and networks show core's reasons, and the summaries with numbers gain "; stale: …". `phase_state`'s "drawn" and `worldmap.has_plates` ask `tectonics.missing`. Not covered: a changed setting does not make a step stale (map.yml is rewritten on every refresh, and only some outputs record their settings), and an area run counts as built. Checked on a copy of maunakea (all blocked after tectonics, erosion off, export stale since the refresh rewrote the SVGs) and on a sample Earth built step by step (all built, then `dem.png` touched: climate and everything after it stale).
   1. **No dialogs — built 2026-11-02.** Nothing in the GUI opens a window of ours any more; the two native file pickers stay behind "browse" keys (decided with Fabian: path field + browse, no recent folders).
      - **`widgets.ConfirmButton(text, action, consequences)`**: `consequences()` returns lines (`None`s dropped); none means it acts on the first press, else the first press arms it — inverted like an error line (`QPushButton[state="armed"]`; the palette has no red) — and shows the lines plus "press again to go on" in its `warning` label, which the page lays out under it. Losing focus (a click on any other button) or `Window.show_page` disarms. Used by delete (always), generate plates (when phase 1 is drawn or seeded), build everything (always: "rebuilds the QGIS projects and scene.blend from scratch", or the no-plates text), and topography, erode, rivers, deserts, networks and refresh, whose one consequence is `Window.inkscape_warning()` (an SVG open in an Inkscape the GUI started). `Window.confirm`, `confirm_svg_rewrite` and `QMessageBox` are gone.
      - **Create asks inline.** The Add page shows the type's required fields as soon as type and parent are chosen: `required_questions` is `sh.utils.required_fields(cls)` less `parent_fields(cls)`, which is exactly what `CreateService._gather` asks, since `_resolve_parents` fills every parent field. `shown_question` (split out of `in_export_units`) gives them the export unit, the description and the mapping format, so a field looks the same whether shown up front or refused later. "create" runs `CreateService` with `AddPage.answer`, which answers from the fields and refuses the rest through `refuse_to_ask`; `AdditionalInputRequiredError.details["questions"]` adds those fields and nothing is written. Only the orbit's own questions arrive that way (`semi_major_axis`, then `strategy` when an orbit is in the way), so a Planet takes three presses. Changing type or parent swaps the fields. The page is in `scrolled()` and the fields sit in a `QVBoxLayout`: in a `QFormLayout` the wrapped descriptions got their size hint, not their height for the width, the same trap the dialog worked around. Old fields are removed with `setParent(None)`; `deleteLater` left them painted under the new ones.
      - **Home** has a path field (Enter opens a folder, an error if it is none) and "browse"; **New world**'s "existing world file" shows a path field and "browse", and "create world" waits for a file that exists.
      - Driven offscreen with `QTest` clicks on copies of maunakea and the sample Earth: each button armed with its text and acted on the second press only, a click elsewhere and a page change disarmed, buttons with nothing to say acted at once, a stand-in open Inkscape armed "build rivers and lakes"; a Planet created in three presses with its units converted (0.8 MEarth, 5300 kg/m³, 26 h); moon_1 deleted in two; a missing world file and a missing folder refused. Grabbed at 450 px for the look.
   2. **Numbers visible.** Split on 2026-11-02 into 2a step strip, 2b gauges for the 29 input fields (a `plausible` range per field in core, reviewed as a table with sources before any code), 2c gauges for the computed values and the system strip. **2a built 2026-11-02**: `widgets.StepStrip` under the heading of the six pipeline pages, two rows of four cells (tectonics, terrain, climate, erosion, rivers, deserts, networks, export), each marked from `pipeline.body_states` (✓ built, ~ stale, · ready, ! blocked, - off, with core's reason as the tooltip) and opening its page when clicked. Only `pipeline.first_open` — the first step blocked, ready or stale — is inverted, and the line under the strip names it with its page and reason ("start here: Simulate Tectonics: no plates drawn in mauna/tectonics/phase-1: …", or "next: …"); steps blocked behind it are dim, since six inverted cells pointed nowhere. Generate World Map shows the strip for map.yml's `body`. The reasons are core's and still name CLI commands. Checked offscreen on maunakea (tectonics first, the rest blocked behind it) and on the sample Earth with a touched DEM (climate first, rivers, deserts and networks stale), a cell click opening its page, screenshots at 450 px. **2b built 2026-11-02**: the ranges are core's (core's CLAUDE.md, *plausible range or a domain*). `widgets.Gauge(low, high, scale, plausible)` is a 16 px bar between its two ends' numbers with a marker at the value, drawn in the row's unit; it is filled solid when a plausible span does not hold the value (tooltip "outside the plausible range …") and dim when it is only a domain. `forms.displayed_span` converts core's SI span into the row's unit (`unit_from_symbol` + `from_si`), `forms.gauged` adds a gauge that follows the field's text as it is typed. The Object Manager has one under every input row with a span, the Add page under every field (its `shown_question` resolves the span with the same stand-in entity as the export unit). Checked offscreen on a copy of maunakea: mauna's density 5.3 kg/m³ reads outside 40-12 600 (its radius comes out 10.1 REarth), typing 5300 brings it inside; screenshots of both pages at 450 px. On a solid bar the black marker at a clamped end is hard to see; the fill is the signal. Found on the way, both fixed: (1) **an unset field lost its unit** — `displayed` dumped `None` and returned no unit, so an unset `axial_tilt` row showed no "deg" and `typed` sent "23" without one, which core reads as SI radians (from the code path; the corrected save writes `axial_tilt: 23.0 deg`, the old save was not reproduced); it now shows the field's export unit. (2) **Picking Orbit on the Add page raised** `EntityDoesNotExistError` and showed no fields since phase 1: its `semi_major_axis` unit depends on the parent, and `required_questions` ran outside a world; `show_required` now runs it through `edits.preview`. The original plan for 2b and 2c: Gauges for computed values on a reference scale with a marker and red out of range (core's field metadata has `minimum`/`maximum`; the seed world has Earth's values) — a density of 5.3 kg/m³ would have shown red; a system strip (star, orbits on a log scale, planet, moons) redrawn while typing; a step strip on the pipeline pages, lit, dim or red from phase 0, with a thumbnail of each step's result (the climate page's Köppen preview is the start).
   3. **Creation wizard**, one page: required Star, Planet (its orbit made as now), Atmosphere, Tectonics; optional moons, Biosphere, Magnetosphere; then map the body and generate plates. Fields start from Sol and Earth, carry their unit beside the input and their gauge, and core checks each step.
   4. **Navigation and look.** A function-key bar replaces the menu cards, each key showing its step's state; inverted input boxes. Nine keys do not fit one row at 450 px, so the bar has two rows (decided with Fabian, 2026-11-02).
   **Decided with Fabian (2026-11-02):**
   - **The 450 px window stays.** A fullscreen web UI comes later, in shamash-server's `web/`, once shamash-gui is done.
   - **Gauges compare against each type's plausible range**, not against Earth. Core's `minimum`/`maximum` are hard limits (a refusal), not plausible ranges, so this needs a new per-field declaration in core, at the declaration site like the units (no central table). A planet's density and a star's mass then each get their own scale.
   - **The wizard writes world.yml only when it is finished and submitted.** Until then the world lives in memory: each step is checked by loading it into a `god.scope()`, as `edits.save` already does around the create dialog, and nothing touches the folder.

## Windows build

Prerequisites on the Windows box:
- [uv](https://docs.astral.sh/uv/)
- Git for Windows: its bash runs `build.sh` and `export.sh`
- Inkscape, QGIS and Blender in their default install folders (`launchers.WINDOWS_INSTALLS` globs them; `QGIS_PYTHON` and `BLENDER` override)
- the shamash monorepo checkout (`<shamash>/core`, `<shamash>/orogen`, `<shamash>/gui`) and naturedynamics beside it (`<shamash>/../naturedynamics`)

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build-windows.ps1
```

It builds a fresh `build\venv` (Python 3.14 via uv), installs the four checkouts non-editable (naturedynamics' editable finder hides it from PyInstaller) and writes `dist\shamash.exe` and `dist\shamash-gui.exe`.

It ran unchanged on Windows 11 on 2026-10-19 (48 MB and 77 MB, no PyInstaller warnings); paths, `--add-data` and the `.ico` needed no fixes. One trap is not the script's: run from inside the Claude desktop app, whose MSIX packaging redirects `%APPDATA%`, uv cannot create or check its `cpython-3.14-…` minor-version junction ("Missing expected target directory for Python minor version link"), and `uv python install --reinstall` fails the same way. `$env:UV_PYTHON_INSTALL_DIR` pointed outside `%APPDATA%` gets round it; a normal terminal does not need it.

The checklist below, in this order (look at the output rather than assuming):

1. The world-first story by CLI (there is no `--version`; the first log line names the version):
   - `shamash.exe new world.yml --empty`
   - `shamash.exe create Star --id sun --set mass=1:MSol --set current_age=4.6:Gyr -w world.yml -y`
   - `shamash.exe create Orbit sun --set semi_major_axis=1:ASol -w world.yml -y`, then `create Planet sun --answer orbit=orbit_1 --set …` with mass, density, albedo_bond, greenhouse_effect, height_observer, rotation_period and subsolar_longitude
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

Core's CLAUDE.md "On Windows" section has the core-side Windows findings.

### What the first Windows run found (2026-10-19)

All four checks passed with one core fix and one workaround. The empty folder went through a star, a planet, an atmosphere and Tectonics, a mapped body, generated plates, a full build (about 20 min, almost all of it the terrain), Draw Networks with its rebuild, and QGIS 4.2.2, Inkscape and Blender 5.1 opened from the home cards with their own DLLs.

Verified:
- the window and `.exe` icons show the logo
- the IBM 3270 font and the menu icons render
- the title bar drags the window
- always-on-top holds over a maximised QGIS
- `python-qgis.bat` is found: the newest of several QGIS installs, by `sorted(glob)`

Fixed in core: `build.sh`'s own `map refresh` rewrote `build.sh` while Git Bash held it open. Windows refuses `os.replace` over an open file (`PermissionError: [WinError 5]`), so Generate World Map stopped at step 2 and left `build.sh.tmp` behind. `_write_script` now leaves an unchanged script alone and removes its `.tmp` when the replace fails (core's CLAUDE.md, Map projects).

Fixed in the GUI the same day. Verified offscreen and with a full build from the rebuilt `.exe`, which took 168 s with the terrain at 1°. The home cards were checked through `launchers.launch` from the source tree, the same call the cards make:
- **Console windows.** Every console program the GUI started opened a terminal window: bash for `build.sh`, `python-qgis.bat`, and `blender.exe` and `inkscape.com` from the home cards. Windows gives a console program started by a windowed one a console of its own. `run_streamed` and `launch` now pass `launchers.NO_WINDOW` (`subprocess.CREATE_NO_WINDOW` on win32, 0 elsewhere). A full build then opened no console at all.
- **Inkscape for `export.sh`.** `export.sh` needs `inkscape` on PATH, and `setup_environment` only set `QGIS_PYTHON` and `BLENDER`, so without Inkscape's `bin` on PATH the build stopped at step 9 with "inkscape not found". `setup_environment` now puts the folder of `launchers.find("inkscape")` first on PATH.
- **`find` prefers the installs on win32.** `WINDOWS_INSTALLS` is globbed before `shutil.which`, for two reasons:
  - `which` follows PATHEXT, which lists `.COM` first, so with Inkscape on PATH a home card started `inkscape.COM`, the console wrapper;
  - the first bash on PATH was MSYS2's (`C:\msys64\usr\bin\bash.exe`), not Git's.
  
  PATH stays the fallback for a program installed elsewhere.
- **A failed job shows its reason.** `LogRelay.emit` sent only `record.getMessage()`, so `sh.logger.exception("%s failed")` read "generate plates failed" and the exception never reached the panel; core logs `MissingModelDataError` at DEBUG. It now appends `record.exc_info[1]`: "generate plates failed: [MISSING_MODEL_DATA] 'terra' is missing core data…". Not Windows-specific.
- **Clipping at 450 px.**
  - A path has no spaces to wrap at, so the home page's path label alone was 387 px wide in a 376 px viewport. The whole page then ran under the scrollbar, the Blender card included. `widgets.breakable` puts a zero-width space after every `\` and `/` (the 3270 font has the glyph), for the home page's path and the New World page's target.
  - Simulate Tectonics needed 503 px of 496 and was the one form page not in `scrolled()`, so its form overlapped the buttons. It scrolls now, like Networks and Climate.
  - Measured on every page offscreen (`page.minimumSizeHint()` against `page.height()`): no page overflows.
- **"Erosion, Rivers & Deserts"** showed without its `&` in the menu: Qt reads a single `&` as a mnemonic. The menu buttons escape it as `&&`; `MENU` keeps the plain title.

### General fixes (2026-10-20)

From Fabian's screenshots of the main menu and of the climate page at 450 px. Verified offscreen on Windows (every page measured, the create flow driven with scripted answers, a broken world opened) and with the rebuilt `.exe`.

- **Nothing runs past the right edge.** `scrolled()` gives its content a horizontal size policy of `Ignored`, so `QScrollArea` sizes it to the viewport and never to its minimum width, and turns the vertical scrollbar always on, so every page has one fixed column width whether it scrolls or not.
  - Before, the home page's three app cards needed 441 px in a 396 px viewport, and the climate lock grid 477 px. With horizontal scrolling off, the rest was simply cut: the menu cards' right borders, the climate inputs, buttons and help text.
  - A content that may not grow needs children that can shrink. `BodyChooser` sizes to `CHOOSER_CHARACTERS` (8) rather than to its longest body id, and the lock grid's "global mean °C (locked)" label wraps.
  - The Object Manager and Plant Colour scroll through `scrolled()` too, instead of their own `QScrollArea`.
  - Checked by walking every visible widget of every page and comparing its right edge with its viewport's (or page's) width: none overflows.
- **More room:** body font 12 → 10 pt (`app.FONT_SIZE`), the log 9 pt, the log panel 130 → 90 px (`LOG_HEIGHT`), and the menu cards 15 → 13 px.
- **One button width.** Buttons span the content column, which is now the same width everywhere. `SettingsForm` has no margins, so its "save … settings" button is no longer indented against the page's other buttons.
- **Disabled icons take the disabled text colour.** Qt's own disabled mode lightens a pixmap, which turned the yellow icons white. `widgets.tinted_icon` renders the SVG at 2× and adds a Disabled pixmap filled with `DISABLED_COLOUR` (`#5c5220`, the QSS disabled colour) through `CompositionMode_SourceIn`.
- **Create asks in the world file's units.** Core asks in SI ("Star mass (kg)"), so a typed 5 meant 5 kg: test-project's star came out at 2.5e-21 MSol. `pages/add.py`'s `in_export_units` wraps the dialog:
  - it finds the asked field on the type being created, or `semi_major_axis` on the Orbit that a Planet or Moon creates on the chosen parent (the only field core asks of another type);
  - it asks in that field's `export_unit`, shows the field description under the question, and answers `value:unit`, which core's `coerce` checks through `resolve_value` like `--set` does;
  - a callable export unit (the Orbit's ASol around a star, km around a planet) is resolved against a stand-in whose parent fields name the chosen parent; the dialog runs inside `edits.save`'s `god.scope()`, so the parent can be summoned;
  - an answer that already has a colon is passed through.
  
  It stays in the GUI so core's question shape does not change; putting the export unit into core's question would serve the CLI too.
- **Create switched to the object already; a failed save did not reach the log.** On Windows `WorldFile.save`'s `os.replace` failed once with `WinError 5` on a just-written world file. `PermissionError` was not in `EDIT_ERRORS`, so it left the Qt slot, and in the windowed `.exe` an uncaught exception goes nowhere: the create screen stayed with an empty log. `EDIT_ERRORS` includes `OSError` now, core retries the replace, and `app.log_uncaught` (`sys.excepthook`) puts any uncaught exception into the log panel as "uncaught <type>: <message>" and still prints the traceback.
- **A world that does not load no longer stops the window.** Core now refuses an albedo or emissivity out of range, which makes test-project's world (albedo_bond 123123) unloadable, and the pages loaded the world in `show_project`, so the window could not even open. `project.load` tries the world once and records `world_error`; `Project.editable` is false then, the world pages show `edits.notice` (the error and "edit world file"), and the home page's edit button stays on so it can be fixed. Core logs the error itself when it is raised.

### Areas (2026-10-20)

Terrain, erosion, hydrology, deserts and networks can run inside one feature of `<id>/areas.gpkg` (core's CLAUDE.md, **Areas**). In the GUI:
- `SettingsForm` shows a chooser for a section's `area` key instead of a number field: "everywhere" (0), then each drawn feature as `fid name`, and a chosen fid that is no longer drawn as "fid (not drawn)" so it is not silently changed. It saves through `set_body_settings` like the other keys. `drawn_areas` reads the file each time the page is shown, and the form's no-change check includes the features, so a polygon drawn in QGIS shows up when the watcher reloads the project. An unreadable areas.gpkg is logged as an error and offers only "everywhere".
- So the topography, erosion, rivers and networks forms got it with no page change; the *Erosion, Rivers & Deserts* page gained a deserts form (its only setting), and lost the AOI polygon count.
- `Project.watched` watches areas.gpkg instead of erosion/aoi.gpkg.
- Verified offscreen on Windows on the sample-Earth project with two areas drawn: the three forms list "everywhere, 1 Africa, 2 Asia", choosing Asia and saving writes `deserts: {area: 2}`, and the reloaded form shows it; screenshot with the theme at 450 px, nothing clipped.
- **Choices** (2026-10-22): a setting listed in `widgets.CHOICES` shows a chooser of labelled values instead of a number field, saved like the others. The one so far is `terrain.continents` ("reconstructed at 0 Ma" / "drawn in continents.gpkg", core's CLAUDE.md, Terrain). `widgets.chooser()` builds both kinds of combo box. Verified offscreen on a copy of ea-test at 450 px.
- **Climate tuning** (2026-11-01): core's `CLIMATE` placement gained `itcz_reach`, `dry_damping`, `rainfall`, `humidity`, `inland_scale` and `mixed_layer` beside `resolution`, so the climate page shows them with **no GUI code at all** — `SettingsForm` builds its rows from `PLACEMENTS[section]`, and `simulate_climate` already commits the form before it runs. The only edit here was six `SLIDER_SPANS` entries. `itcz_reach`'s span starts at 0.1, not 0: core refuses 0, and a slider that can reach a refused value is a trap. Driven offscreen on a copy of ea-test: the rows show map.yml's values, each slider moves its field and each field its slider, `commit()` writes only what changed, and no widget passes the right edge at 450 px. It does make the climate page the longest in the app — only three of the seven settings are above the fold — so grouping them is the obvious follow-up if it reads as a wall.

Open, in the GUI:
- **Generate plates deletes the drawn (empty) `plates.gpkg` even when it fails**: phase-1 went from "drawn ✓" to "drawn -".
- **The home page said "world changed"** after a full build that followed the last world edit. Not investigated.
- Object Manager:
  - add object defaults to Atmosphere on an empty world
  - add child… does not preselect the selected entity as parent
  - the field list shows four rows at a time
- **In QGIS's seam view (`equirectangular-180`), every plate edge crossing 0° is drawn the long way**, as a red line across the whole map: QGIS does not split a line at the view's own antimeridian (qgis/QGIS#30902). The data is right: rendered through PyQGIS on a generated Earth, the default view is clean, and no GeoJSON output has an edge wider than 180° except the polar closures. In Mollweide the plates' edges along ±180° and the poles have only their end points, so QGIS draws chords across the map; densifying them to 1° in `build_project.py`'s `fill_from_seed` (core) would fix that view.

### Create dialog (2026-10-20)

The dialog is gone since 2026-11-02 (Open 5, phase 1: the fields are on the Add page); the format rule below still holds, the sizing note is history.

- **`atm_composition` is asked with its typed format.** Core's description gives the world file's form (`{o_2: 20.95, …}`), which `coerce` refuses as "expected a number"; it reads `o_2=20.95,co_2=0.04`. `in_export_units` puts `MAPPING_FORMAT` before the description of any dict field and `MAPPING_EXAMPLE` as the input's placeholder.
- **The dialog is the window's width and as tall as its wrapped text.** A top-level QDialog is sized from its labels' size hints, not their height for the width they get: the longer hint got 60 px of the 75 it needed and lost its first and last lines, and the dialog came out 533 px wide. `dialog_ask` sets `setFixedSize(width, form.totalHeightForWidth(width))` with the main window's width. A fixed width alone, `ensurePolished()` or a QVBoxLayout did not help.
- Verified offscreen: an Atmosphere created on a planet through the add page, both dialogs at 450 px with every label at its full height, and the composition written as a mapping.

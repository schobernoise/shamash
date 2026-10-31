# Third-party software in the shamash executables

shamash-gui is MIT-licensed (`LICENSE`). The executables `shamash-gui` and `shamash` are built with PyInstaller and carry Python, the packages below and the libraries they link. Each release attaches a `licenses` folder with the licence files of every bundled Python package (`licenses/python/`) and, on Linux, the copyright file of every system library the executables carry (`licenses/ubuntu/`, collected from the Ubuntu 22.04 build image).

| Component | Licence | Text | Source |
|---|---|---|---|
| Qt 6 | LGPL-3.0-only | `licenses/LGPL-3.0.txt`, `licenses/GPL-3.0.txt` | https://download.qt.io/official_releases/qt/ |
| PySide6, shiboken6 (Qt for Python) | LGPL-3.0-only | `licenses/LGPL-3.0.txt`, `licenses/GPL-3.0.txt` | https://download.qt.io/official_releases/QtForPython/ |
| ICU 73, shipped with Qt on Linux | Unicode | `licenses/ICU.txt` | https://github.com/unicode-org/icu/releases/tag/release-73-2 |
| GEOS, shipped with shapely | LGPL-2.1-or-later | `licenses/python/shapely-*/licenses/LICENSE_GEOS` | https://libgeos.org |
| numpy, with OpenBLAS, LAPACK, the GCC runtime and libquadmath | BSD-3-Clause and others | `licenses/python/numpy-*/` | https://numpy.org |
| shapely, PyYAML, ruamel.yaml, rich, markdown-it-py, mdurl, Pygments | BSD or MIT | `licenses/python/` | PyPI |
| shamash-core, shamash-orogen, naturedynamics | MIT | `licenses/python/` | PyPI |
| Python and the libraries its standard library links | PSF-2.0 and others | https://docs.python.org/3/license.html | https://www.python.org |
| PyInstaller bootloader | GPL-2.0-or-later with the bootloader exception, which leaves the bundled program's licence free | https://github.com/pyinstaller/pyinstaller/blob/develop/COPYING.txt | https://pyinstaller.org |
| 3270 Nerd Font, subset to the character ranges the interface uses | BSD-3-Clause | `src/shamash_gui/fonts/LICENSE-3270.txt` | https://github.com/ryanoasis/nerd-fonts |
| Menu icons from game-icons.net | CC BY 3.0 | `src/shamash_gui/icons/CREDITS.md` | https://game-icons.net |

## The sample Earth and Moon

`shamash map init BODY DIR` on the seed world starts from NASA, NOAA and Natural
Earth rasters. They are **not** in the executable: it downloads them once from
the `samples-v1` release of https://codeberg.org/schobernoise/shamash, checks
them against the release's `.sha256` and keeps them under
`$XDG_CACHE_HOME/shamash/samples` (`%LOCALAPPDATA%\shamash\samples` on Windows).
Their sources and terms are on the About page and in the `ATTRIBUTION.md` that
`map init` writes beside the project. `SHAMASH_SAMPLES` points at a local copy
instead, for an offline machine.

## The LGPL libraries

Qt, PySide6, shiboken6 and GEOS are linked dynamically. The executable unpacks them as separate shared libraries into a temporary folder at start and loads them from there. To run shamash with a modified version of one of them, rebuild the executable with `packaging/` (see `README.md`, *Building the executables*) after installing the modified library into the build environment.

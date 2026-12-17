---
tags:
title: naturedynamics
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
## Facts

### What it is
- A general physics library of constants, equations and formulas, organised by domain; shamash-core's physics backend.
- A fork of https://github.com/reumer06/fphysics, extended for worldbuilding.
- A separate git repository at `~/Dev/projects/naturedynamics`, not part of the shamash monorepo.
- Licence: MIT. Version 1.10.

### Install and run
- From PyPI: `pip install naturedynamics`; `pip install shamash-core` pulls it in (core requires `naturedynamics>=1.10`).
- In core's development venv, editable from the sibling checkout: `uv pip install --python venv/bin/python -e ../../naturedynamics`.
- Check that the editable install is in effect: `venv/bin/python -c "import naturedynamics; print(naturedynamics.__file__)"` must print a path under `~/Dev/projects/naturedynamics`; `venv/bin/python -m pip install -e ../../naturedynamics --no-deps` restores it.
- No Makefile; `requirements.txt` holds the runtime dependencies, `requirements-dev.txt` the development tools.
- Runtime dependencies: `numpy>=1.19.0`, `scipy>=1.7.0`, `matplotlib>=3.3.0`. `requires-python = ">=3.8"`.
- Usage: `import naturedynamics as nd`, then `nd.constants.SPEED_OF_LIGHT`; formulas from their leaf module, e.g. `from naturedynamics.relativity.general import schwarzschild_radius`.

### Architecture
- Flat layout: the package is `naturedynamics/` at the repository root (setuptools `packages.find` with `where = ["."]`, namespaces on).
- `constants.py`: physical constants in SI, mostly hardcoded literals; the top-level `__init__.py` imports it and sets `__version__`.
- `utils/units.py`: the typed unit vocabulary, one `Enum` per dimension (`LengthUnit`, `MassUnit`, ...), so converting between dimensions is a type error; shamash's unit vocabulary lives here.
- `utils/conversions.py`: per-dimension factor tables and conversion functions; temperature is a 4×4 matrix of from→to functions because its scales have offsets.
- `utils/decorators.py`, `utils/validators.py`, `utils/plotting.py`: helpers.
- `astrophysics/`: `stellar`, `planetary`, `orbital`, `atmospheric`, `photometry`, `insolation`, `tidal`, `eclipses`, `magnetism`, `galactic`, `cosmology`; the modules shamash uses most.
- `geophysics/`: `convection`, `plate_kinematics`.
- `biophysics/`: `photosynthesis`, `productivity` (Miami model, Eppley's plankton growth), `biomechanics`, `diffusion`, `membrane`, `neuroscience`.
- Further domains: `mechanics`, `thermodynamics`, `electromagnetism`, `quantum`, `relativity`, `nuclear`, `plasma`, `solidstate`, `statistical_mechanics`, `oscillations`, `laws`, `mathematical`, `computational`, `experimental`, `applications`, `solutions`, `tools`, `data` (`CIE_CMF.py`, materials, spectroscopic data).
- Most domain folders carry a `README.md`.

### Conventions
- shamash-core imports leaf modules directly (`from naturedynamics.astrophysics import stellar`); attribute traversal from a bare `import naturedynamics` does not reach subpackages.
- Physics formulas for shamash belong only here, never inlined in core's models; search all domain folders before adding one (sound speed exists in `mechanics/sound.py` and `oscillations/acoustics.py`).
- New units are added in `utils/units.py` here; core's `utils/units.py` is a pure re-export shim.
- Modules carry docstrings (unlike shamash-core).
- Formatting: black, line length 88, target `py38`.
- pytest is configured (`testpaths = ["tests"]`) but the repository has no `tests/` folder.

### Releases
- Distribution name `naturedynamics`, on PyPI.
- Tags `v<version>` (latest `v1.10`), on a commit named "Release <version>".
- Remotes: `origin` (development) and `codeberg` (`https://codeberg.org/schobernoise/naturedynamics.git`).
- Built wheels and sdists sit in `dist/` (1.8, 1.9, 1.10).
- `pyproject.toml`'s project URLs still point at GitHub (`github.com/schobernoise/naturedynamics`).

### Where the facts come from
- naturedynamics: `README.md`, `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `naturedynamics/__init__.py`, `naturedynamics/utils/units.py`, the package layout, `git tag`, `git log`, `git remote -v`.
- `core/CLAUDE.md`, *Setup and commands*, *Import conventions*, *Physics backend*; `core/pyproject.toml`; root `CLAUDE.md`.

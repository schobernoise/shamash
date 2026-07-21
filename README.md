# QWorldCreator

When you first start the application you are greeted with an empty project. As template project you can load earth.

Basically the first thing that needs to be implemeneted is a matrix of constants on the one side and variables on the other side. The variables on the other side get enabled more and more, the more constants are filled in.

## Notebooks

The `notebooks/` directory contains [marimo](https://marimo.io) notebooks that
implement this input-matrix / output-matrix idea interactively:

- `worldsmith.py` / `atm.py` — ported from the closed-form approximations in
  `ressources/The WorldSmith 8.00 - Constructed World I 2025.xlsx`.
- `orbital_mechanics.py` — a star with any number of planets and moons,
  modelled as Keplerian two-body systems via
  [omniastro](https://github.com/schobernoise/omniastro) (a maintained fork
  of poliastro) instead of polynomial fits, plus a numerical N-body
  integrator (`scipy.integrate.solve_ivp`) for the planets' mutual
  perturbations. Star mass/age drive stellar-structure and habitable-zone
  estimates ported from `worldsmith.py`; each planet gets its own
  orbital-mechanics output matrix (period, periapsis/apoapsis, speeds, Hill
  sphere, escape velocity) and, via omniastro's custom-atmosphere model, a
  layered-atmosphere output matrix (temperature/pressure/density/sound speed
  at a chosen altitude) from a user-defined gas composition; moons orbit a
  chosen parent planet hierarchically with a Hill-sphere stability check;
  and a scrubbable (or auto-playing) time slider animates everyone's
  position at once. All inputs are live-editing spreadsheet tables
  (`mo.ui.data_editor`) — add or delete rows for however many planets,
  moons, or atmosphere species you want.

These notebooks run in their own venv, kept separate from the rest of the
package because omniastro needs Python 3.12+:

```sh
make venv       # uv venv --python 3.13 venv && uv pip install -e ".[notebooks]"
make notebook   # marimo edit notebooks/orbital_mechanics.py
```

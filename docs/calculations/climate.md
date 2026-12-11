---
tags:
title: Climate
cover:
draft: true
updated: 2026-12-11T20:00:00
---
## Facts

### What it is
- A body's climate from its heights and its planet's parameters: monthly temperature, precipitation and surface winds, ocean currents and sea ice, and from them the [[calculations/koeppen-geiger-climate|Köppen-Geiger classes]].
- A worldbuilding model fast enough to rerun after every change of the map, not a GCM; it replaced ExoPlaSim (about 7.5 min per orbit of a test world, Linux only).
- Always global: an energy balance and moisture transport have no regional form, so an area setting does not apply.
- Runs per [[concepts/snapshots|snapshot]] on [[calculations/terrain|terrain]]'s DEM (not the eroded one); [[calculations/hydrology|hydrology]], [[calculations/dem-erosion|erosion]], [[calculations/deserts|deserts]], [[calculations/networks|networks]] and [[calculations/texture|texture]] read it.

### Inputs
- The DEM, averaged onto the climate grid (land share and mean land height per cell).
- `climate/planet.json`, written by shamash-core from the world model: radius, gravity, rotation, orbit and axial tilt, surface pressure, Bond albedo, greenhouse effect, surface temperature, whether there is an ocean.
- Six settings that are a choice about the world rather than physics: `itcz_reach`, `dry_damping`, `rainfall`, `humidity`, `inland_scale`, `mixed_layer`.

### How it works (orogen `climate.build`)
1. Temperature: a seasonal energy balance model on the lon/lat grid, C dT/dt = Q (1 − albedo) − outgoing + div(D grad T), after Budyko 1969 and Sellers 1969 in the two-dimensional seasonal form of North, Cahalan & Coakley 1981. Outgoing radiation is linearised about the body's own equilibrium temperature, so the global mean is the body's own surface temperature; ice and snow brighten the albedo while its global mean stays the body's Bond albedo.
2. Heat transport: diffusion of moist static energy (Hwang & Frierson 2010, saturation by the Magnus formula of Alduchov & Eskridge 1996), D scaled from Earth by pressure, heat capacity, molar mass and rotation as in Williams & Kasting 1997; zonal mixing 0.1 of meridional; solved implicitly (Thomas algorithm, cyclic by Sherman-Morrison).
3. Dry land runs hotter: the radiative slope is damped by `dry_damping` where the air is dry (Byrne & O'Gorman 2013), with the global imbalance removed in closed form.
4. Circulation: the Hadley cell's width from Held & Hou 1980, anchored to Earth's 30°; cells alternate thermally direct and indirect to the pole and follow the ITCZ, the warmest air within `itcz_reach` of the Hadley width; winds turn with Coriolis per hemisphere.
5. Ocean: wind-driven gyres from the Stommel 1948 model, solved by red-black SOR; the mixed layer is carried along them semi-Lagrangian with a global energy fixer; Ekman upwelling cools coasts where the wind drives water offshore.
6. Sea ice: an enthalpy state after Wagner & Eisenman 2015, its cover continuous in enthalpy after Hibler 1979's lead-closing thickness (1.0 m).
7. Precipitation: wet at the ITCZ and along the storm tracks, dry where air descends, more in warm air (Clausius-Clapeyron), less the further air has come over land (`inland_scale`) and the more it has climbed (a semi-Lagrangian sweep upwind), more on windward slopes; scaled by `rainfall`.
8. Spin-up: orbit after orbit until no cell's orbit mean moves more than the convergence limit, at most 60 orbits.
9. Köppen-Geiger classes per DEM cell from the monthly fields interpolated to each cell and the temperature lowered to its own height ([[calculations/koeppen-geiger-climate|Köppen-Geiger climate]]).

### Output
- Monthly-derived temperature (mean, warmest, coldest) and precipitation grids, sea-ice months, solstice wind arrows, ocean current arrows, `koppen.asc` on the DEM grid, and `climate.json` recording the settings used, the annual gradient and whether the planet is nearly uniform.

### Numbers
- Earth's climate takes about 2 s at 5°, 20 s at 1° and 27 min at 0.25° (settings page); a climate that settles needs 32–43 orbits on Earth at 1°.
- The default `rainfall` 3.7 mm/day gives Earth about 1000 mm a year (1003 mm measured).
- Earth at 1° against Beck et al. 2018: 57.8 % of land by area in the right main class (A 59.1, B 47.4, C 57.2, D 49.5, E 89.7 %); 56.8 % on ETOPO heights with the classes per DEM cell.
- Each setting alone on Earth at 1° (57.4 % at the defaults, before sea ice): `itcz_reach` 0.65 gives 55.9 %, `dry_damping` 1.0 53.1 %, `rainfall` 5.0 56.5 %, `inland_scale` 1500 54.4 %, `mixed_layer` 100 52.9 %, `humidity` 0.6 59.9 % (not adopted: it weakens the poleward transport).
- Ocean currents on Earth: gyres of 21 Sv, the fastest current 0.79 m/s, every boundary current in the right direction, western ones 4–7 times faster than eastern; London 6/13/0 °C, Cfc.
- Sea ice on Earth: 20.7 / 4.6 M km² in the north at most / least (real 15.6 / ~6.3), 30.4 / 7.9 in the south (real ~19 / ~4.3).
- A planet whose tropics − poles contrast is below 5 K, or whose Held–Hou width is under 1°, gets one cell per hemisphere reaching the pole; normal worlds measured have contrasts of 23 K and more.

### Limits
- Oceans boil off: a body whose mean surface temperature reaches water's boiling point at its surface pressure, or 374 °C, has no sea and no rain; map.yml keeps `ocean: true`, so the oceans return when it cools.
- No Indian monsoon wet season of the right length: Kolkata comes out Csa with a 2-month wet season against the real 5.
- Arctic land summers too cold, interior winters too cold (Irkutsk −44 °C, Norilsk −52 °C), the Amazon and Congo half as wet as they are.
- Southern sea ice is 1.6× too large in winter and 1.8× in summer: there is no Antarctic Circumpolar Current; the northern winter ice reaches the North Sea (no North Atlantic Drift beyond the gyres).
- No equatorial cold tongue and no thermohaline overturning; the currents are solved on the lon/lat plane without the sphere's metric terms.
- The 6.5 K/km lapse rate (0.65 of the dry adiabat) freezes high plateaus: Tibet comes out −10.7 °C in July against Lhasa's +16 °C.
- Above an axial tilt of about 54° the poles run warmer than the tropics; the climate then uses one cell per hemisphere and may not converge within its orbit budget.
- Rain is interpolated, not downscaled, so rain shadows are as coarse as the climate grid.

### Where the facts come from
- `orogen/CLAUDE.md`: *The climate model*, *Surface wetness*, *Letting the rain belt reach its own Hadley edge*, *Climate tuning as settings*, *High obliquity*, *Sea ice*, *Ocean currents*, *Progress*, `climate.py`, `ocean.py`.
- `core/CLAUDE.md`: *Oceans boil off*.
- `docs/development/definitions/layers/climate.md`, `docs/development/shamash-orogen.md`.

Settings and sources: [[development/definitions/layers/climate|Climate settings]].

---
tags:
title: Climate
cover: "[[calculation-climate.webp]]"
draft: false
updated: 2027-01-02T00:30:00
ai-written: true
---
![[calculation-climate.webp]]
- A body's climate from its heights and its planet's parameters: monthly temperature, precipitation and surface winds, ocean currents and sea ice, and from them the [[calculation-koeppen-geiger-climate|Köppen-Geiger classes]].
- A worldbuilding model fast enough to rerun after every change of the map, not a GCM; it replaced ExoPlaSim (about 7.5 min per orbit of a test world, Linux only).
- Always global: an energy balance and moisture transport have no regional form, so an area setting does not apply.
- Runs per [[snapshots|snapshot]] on [[calculation-terrain|terrain]]'s DEM (not the eroded one); [[calculation-hydrology|hydrology]], [[calculation-dem-erosion|erosion]], [[calculation-deserts|deserts]], [[calculation-networks|networks]] and [[calculation-texture|texture]] read it.

### Inputs
- The DEM, averaged onto the climate grid (land share and mean land height per cell).
- `climate/planet.json`, written by shamash-core from the world model: radius, gravity, rotation, orbit and axial tilt, surface pressure, Bond albedo, greenhouse effect, surface temperature, whether there is an ocean. For a planet that always shows its star the same face also `subsolar`: latitude, longitude and light of the point under the star at each of the year's 96 steps.
- Six settings that are a choice about the world rather than physics: `itcz_reach`, `dry_damping`, `rainfall`, `humidity`, `inland_scale`, `mixed_layer`.

### Algorithmic Steps ([[shamash-orogen]] `climate.build`)
1. Temperature: a seasonal energy balance model on the lon/lat grid, C dT/dt = Q (1 − albedo) − outgoing + div(D grad T), after Budyko 1969 and Sellers 1969 in the two-dimensional seasonal form of North, Cahalan & Coakley 1981. With a sea, outgoing radiation is linearised about the body's own equilibrium temperature, so the global mean at sea level stays near the body's own surface temperature. Without a sea it follows the exact T⁴ law, and the mean is lower the more the temperature differs from place to place: Earth without its sea has 9 instead of 14 °C at sea level, with a hundredth of its air 1 °C. On a planet that always shows its star the same face, light falls only on the day side, by the height of the star; ice and snow brighten the albedo while its global mean stays the body's Bond albedo.
2. Heat transport: diffusion of moist static energy (Hwang & Frierson 2010, saturation by the Magnus formula of Alduchov & Eskridge 1996), D scaled from Earth by pressure, heat capacity, molar mass and rotation as in Williams & Kasting 1997, with no more transport for a planet that turns slower than Earth (Kaspi & Showman 2015, whose transport hardly changes there); zonal mixing 0.1 of meridional; solved implicitly (Thomas algorithm, cyclic by Sherman-Morrison). On a planet that always shows its star the same face D is scaled from 1.5 instead of 0.2 W/m²/K, without the rotation term and equal in both directions, fitted to TRAPPIST-1 e in Haqq-Misra 2026.
3. Dry land runs hotter: the radiative slope is damped by `dry_damping` where the air is dry (Byrne & O'Gorman 2013), with the global imbalance removed in closed form.
4. Circulation: the Hadley cell's width from Held & Hou 1980, anchored to Earth's 30°; cells alternate thermally direct and indirect to the pole and follow the ITCZ, the warmest air within `itcz_reach` of the Hadley width; winds turn with Coriolis per hemisphere. A planet that always shows its star the same face has no such cells: its surface wind blows from everywhere to the mean point under the star, and `itcz_reach` changes nothing.
5. Ocean: wind-driven gyres from the Stommel 1948 model, solved by red-black SOR, for a planet slower than Earth at Earth's rotation rate; the mixed layer is carried along them semi-Lagrangian with a global energy fixer; Ekman upwelling cools coasts where the wind drives water offshore.
6. Sea ice: an enthalpy state after Wagner & Eisenman 2015, its cover continuous in enthalpy after Hibler 1979's lead-closing thickness (1.0 m).
7. Precipitation: wet at the ITCZ and along the storm tracks, dry where air descends, more in warm air (Clausius-Clapeyron), less the further air has come over land (`inland_scale`) and the more it has climbed (a semi-Lagrangian sweep upwind), more on windward slopes; scaled by `rainfall`. The storm track nearest each pole fades towards it over 1.5 instead of 0.4 of its cell's width, and poleward of the Hadley cell the moisture always comes from the equator's side. Both are fitted to measured polar snow (Palerme et al. 2014, Behrangi et al. 2016), not derived. On a planet that always shows its star the same face the rain belt lies around the point under the star instead, 40° wide (a guess; no source found).
8. Spin-up: orbit after orbit until the cells' orbit means move by less than 0.005 K on average (weighted by area), at most 60 orbits. A planet that always shows its star the same face starts at 300 K everywhere, or at its own mean if that is warmer, and gets at most 200: with a year shorter than Earth's it first takes the steps of an Earth year, then, once settled, its own. In thin air the steps are shorter.
9. Köppen-Geiger classes per DEM cell from the monthly fields interpolated to each cell and the temperature lowered to its own height ([[calculation-koeppen-geiger-climate|Köppen-Geiger climate]]).

### Output
- Monthly-derived temperature (mean, warmest, coldest) and precipitation grids, sea-ice months, solstice wind arrows, ocean current arrows, `koppen.asc` on the DEM grid, `monthly.npz` with the twelve months of temperature and precipitation on the climate grid (the first month starts at the March equinox), and `climate.json` recording the settings used, the annual gradient, whether the planet is nearly uniform, and `change_k`, how far the climate still moved in its last orbit. On a planet that always shows its star the same face climate.json has no gradient, Hadley width or number of cells, and both solstice wind files hold the same winds.

### Numbers
- Earth's climate takes about 2 s at 5°, 20 s at 1° and 15 min at 0.25° (settings page); Earth at 1° settles after 23 orbits.
- The default `rainfall` 3.7 mm/day gives Earth about 1100 mm a year (1086 mm measured).
- Earth at 1° against Beck et al. 2018: 61.7 % of land by area in the right main class (A 62.2, B 47.6, C 57.1, D 64.0, E 89.8 %).
- Polar snow on Earth at 1°, a year: Antarctica north of 82° S 74 mm (real 171), its plateau above 2250 m 31 mm (real 36), 55–80° N 453 mm (real 596).
- Each setting alone on Earth at 1° (57.4 % at the defaults, before sea ice): `itcz_reach` 0.65 gives 55.9 %, `dry_damping` 1.0 53.1 %, `rainfall` 5.0 56.5 %, `inland_scale` 1500 54.4 %, `mixed_layer` 100 52.9 %, `humidity` 0.6 59.9 % (not adopted: it weakens the poleward transport).
- Ocean currents on Earth: gyres of 21 Sv, the fastest current 0.79 m/s, every boundary current in the right direction, western ones 4–7 times faster than eastern; London 6/13/0 °C, Cfc.
- Sea ice on Earth: 20.7 / 4.6 M km² in the north at most / least (real 15.6 / ~6.3), 30.4 / 7.9 in the south (real ~19 / ~4.3).
- A planet whose tropics − poles contrast is below 5 K, or whose Held–Hou width is under 1°, gets one cell per hemisphere reaching the pole; normal worlds measured have contrasts of 23 K and more.

### Limits
- A planet with 0.01 to 1 days per year is computed as if every place had day and night. The layer and the log say so.
- A planet with less than 0.01 days per year always shows its star the same face and gets a day side and a night side. Clouds under the star are missing, which would cool it; the width of the rain around that point, 40°, is a guess; the heat transport is fitted to one modelled planet, TRAPPIST-1 e (Haqq-Misra 2026). No air is lost to frost, however cold the night side gets. With a sea under 0.02 bar or less it does not settle.
- Oceans boil off: a body whose mean surface temperature reaches water's boiling point at its surface pressure, or 374 °C, has no sea and no rain; map.yml keeps `ocean: true`, so the oceans return when it cools.
- No Indian monsoon wet season of the right length: Kolkata comes out Csa with a 2-month wet season against the real 5.
- Some cold interiors too wet: Yakutsk gets 614 mm a year, about 240 in reality. Coastal Antarctica still gets less than half its snow.
- Arctic land summers too cold, interior winters too cold (Irkutsk −44 °C, Norilsk −52 °C), the Amazon and Congo half as wet as they are.
- Southern sea ice is 1.6× too large in winter and 1.8× in summer: there is no Antarctic Circumpolar Current; the northern winter ice reaches the North Sea (no North Atlantic Drift beyond the gyres).
- No equatorial cold tongue and no thermohaline overturning; the currents are solved on the lon/lat plane without the sphere's metric terms.
- The 6.5 K/km lapse rate (0.65 of the dry adiabat) freezes high plateaus: Tibet comes out −10.7 °C in July against Lhasa's +16 °C.
- Above an axial tilt of about 54° the poles run warmer than the tropics; the climate then uses one cell per hemisphere and may not converge within its orbit budget.
- Settled is an average: single cells at the ice edge may still change from orbit to orbit, and sea ice can be up to a fifth thinner than after 60 orbits. Very cold worlds at 5° and years of about 60 days or less are not settled after 60, unless the planet always shows its star the same face: the test Earth with a 30 day year then settles after about 70.
- Rain is interpolated, not downscaled, so rain shadows are as coarse as the climate grid.

Settings: [[settings-climate|Climate settings]]

> [!info] Sources and Further Reading
> #### Sources
> - [Held & Hou (1980)](https://doi.org/10.1175/1520-0469(1980)037%3C0515:NASCIA%3E2.0.CO;2)
> - [Hwang & Frierson (2010)](https://doi.org/10.1029/2010GL045440)
> - [Alduchov & Eskridge (1996)](https://doi.org/10.1175/1520-0450(1996)035%3C0601:IMFAOS%3E2.0.CO;2)
> - [Cahalan & Coakley (1981)](https://doi.org/10.1029/RG019i001p00091)
> - [Williams & Kasting (1997)](https://doi.org/10.1006/icar.1997.5759)
> - [Kaspi & Showman (2015), *Atmospheric dynamics of terrestrial exoplanets over a wide range of orbital and atmospheric parameters*](https://arxiv.org/abs/1407.6349)
> - [Haqq-Misra (2026), *Exploring TRAPPIST-1 Climate States with an Energy Balance Model*](https://doi.org/10.33232/001c.165290)
> - [Hibler (1979)](https://doi.org/10.1175/1520-0485(1979)009%3C0815:ADTSIM%3E2.0.CO;2)
> - [Wagner & Eisenman (2015)](https://doi.org/10.1175/JCLI-D-14-00654.1)
> - [Ferreira et al. (2014), *Climate at high-obliquity*](https://doi.org/10.1016/j.icarus.2014.09.015)
> - [Stommel (1948)](https://doi.org/10.1029/TR029i002p00202)
> - [Palerme et al. (2014), *How much snow falls on the Antarctic ice sheet?*](https://doi.org/10.5194/tc-8-1577-2014)
> - [Behrangi et al. (2016), *Status of high-latitude precipitation estimates from observations and reanalyses*](https://doi.org/10.1002/2015JD024546)
> - [Beck et al. (2018)](https://doi.org/10.1038/sdata.2018.214)
> - [Kottek et al. (2006)](https://doi.org/10.1127/0941-2948/2006/0130)
> - [Peel et al. (2007)](https://doi.org/10.5194/hess-11-1633-2007)
> 

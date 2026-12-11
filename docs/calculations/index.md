---
tags:
title: Calculations
cover:
draft: true
updated: 2026-12-11T20:00:00
---
## Facts

### What it is
- One page per calculation shamash runs: the map layers built per [[concepts/snapshots|snapshot]], in order tectonics → terrain → climate → erosion → hydrology → deserts → networks, plus texture, and the world-model calculations behind them.
- Each page lists facts: what it is, inputs, the algorithms and their papers, output, measured numbers, limits, and where the facts come from.

### Pages
- [[calculations/tectonics|Tectonics]]: plates turned rigidly about their Euler poles to the snapshot's present, with the crust riding on them (after Cortial et al. 2019).
- [[calculations/mantle-convections|Mantle convections]]: the Tectonics entity's Rayleigh number, heat flux, plate speed, convection degree and lid regime, scaled from Earth, and the flow field generated plates come from.
- [[calculations/terrain|Terrain]]: one DEM from the plate boundaries, crust roots and ranges grown for 20 Myr by the stream power law.
- [[calculations/climate|Climate]]: a seasonal energy balance model with Hadley cells, wind-driven gyres and sea ice; 57.8 % of Earth's land in the right Köppen main class.
- [[calculations/koeppen-geiger-climate|Köppen-Geiger climate]]: Kottek et al. 2006's classes per DEM cell, coloured as Beck et al. 2018.
- [[calculations/dem-erosion|Erosion]]: rivers and glaciers carve the DEM and deposit sediment by Yuan et al. 2019's law; off unless a duration is set.
- [[calculations/hydrology|Hydrology]]: rivers, lakes, closed basins and salt flats by Priority-Flood, D8 and a Fill-Spill-Merge water balance.
- [[calculations/deserts|Deserts]]: sand seas in arid basins and their dune types from the solstice winds.
- [[calculations/networks|Networks]]: Zipf-sized cities on a suitability score, roads and sea lanes by one multi-source Dijkstra, night lights.
- [[calculations/texture|Texture]]: a heuristic colour map from Thornthwaite's moisture index, relief shading and noise.
- [[calculations/plant-color|Plant color]]: the colour of plant life from the star's spectrum through a two-band pigment model (after Kiang et al. 2007); Earth gives `#B3F49A`.
- [[calculations/stellar-hierarchy|Stellar hierarchy]]: what can be parent of what, from galaxy to moon, with belts, asteroids and comets.
- [[calculations/biomass|Biomass]]: no facts collected yet.

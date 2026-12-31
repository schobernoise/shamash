---
tags:
title: Networks
cover:
draft: false
updated: 2026-12-31T12:00:00
ai-written: true
---


### What it is
- Places cities and other objects, routes roads and sea lanes between the cities, and paints night lights.
- Three steps: settlements (cities and objects), networks (roads and lanes), lights.
- Runs per [[snapshots|snapshot]] after [[calculation-hydrology|hydrology]], on one 0.25° grid.

### Inputs
- The DEM (eroded when [[calculation-dem-erosion|erosion]] ran), coarsened to 0.25°, and the relief inside each coarse cell (the standard deviation of the fine DEM).
- The [[calculation-climate|climate]] (temperatures, rain, Köppen classes per DEM cell) and hydrology's rivers and lakes.
- Fixed cities drawn in `cities.gpkg`.
- Settings: `cities`, `largest`, `zipf`, `spacing`, `seed`, `navigable`, `sea_lanes`, `area`.

### How it works (orogen `settlements`, `networks`, `lights`)
1. Suitability: every cell scored as prod (0.3 + f)^w over factors in 0..1: cultivable climate (weight 3; growing degree days times the moisture index AET/PET, after the form of Ramankutty et al. 2002), coast 0.5, river 0.5, flat 0.5, lake 0.25. Not habitable: water, and land whose warmest month is at or below 0 °C.
2. Populations: Zipf's law, the r-th city has `largest` / r^`zipf` people (Zipf 1946; Gabaix 1999).
3. Placement: fixed cities first; then each city draws its cell by weighted chance, probability proportional to score⁴, outside the exclusion disc of every city placed before it, `spacing` × (P/P1)^0.5 km.
4. Objects (mines, temples and other kinds): the same scoring and weighted chance per recipe, each kind with its own seeded generator.
5. Travel cost: Tobler's walking time (Tobler 1993), times (1 + height / `HEIGHT_SCALE`) and (1 + relief / `RELIEF_SCALE`); navigable rivers (from `navigable` m³/s) cost 0.25 and sea 0.1 of flat ground per km; the sea is entered only at a port's harbour.
6. Regions: one multi-source Dijkstra (Dijkstra 1959) from every city at once; the regions form a Voronoi diagram in travel cost, and their adjacency is the road graph, each edge through the cheapest border crossing.
7. Traffic: gravity flows between every pair of cities (exponent 2 on cost; Zipf 1946 used 1), routed along the cheapest chain of edges, set each edge's class: highway, road, track; sea edges are kept as lanes.
8. Detours: a road is left out when the way over the other roads takes at most 1.3 times as long, the cheapest roads kept first (the greedy spanner of Althöfer et al. 1993). Highways and sea lanes always stay, so no city loses its connection. The traffic of step 7 is not counted again.
9. Lanes are straightened by line of sight ("string pulling").
10. Night lights: a Gaussian glow per city, radius from 20 to 120 km by the square root of population, stretched by 1/cos(latitude); highways faintly lit.

### Output
- `cities.geojson` (name, population, rank, port, fixed), `objects.geojson`, `suitability.png`, `roads.geojson`, `night.png`, and summaries in `settlements.json` and `networks.json`.

### Numbers
- Calibrated against Black Marble night lights on Earth (a 0.25° cell is lit when over 5 % of its pixels are bright; 6.3 % of habitable land): of the top 1 % of scored cells, 19–20 % are lit with plant productivity (the Miami model, Lieth 1975) as the base and 29 % with the cultivable climate; with weighted chance 30–34 % of cities land on lit cells over three seeds.
- Coast weight 0.5 puts about 55 % of cities inland (59 % of lit cells are more than 120 km inland).
- On Earth (100 cities, seed 0): 27 highways, 62 roads, 89 tracks, 8 lanes, 6 island cities unconnected; before step 8 existed.
- Step 8 shortens the network by 15–40 % on six test worlds and makes travel, weighted by traffic, 0.3–0.9 % longer. On Earth with 300 cities it leaves 72 highways, 140 roads and 115 tracks of 72, 165 and 237.
- One flood over all land and sea at 0.25° (1 M cells) takes 2.0–2.5 s; settlements 6.7 s and networks 4.6 s on Earth.
- Sub-grid relief per cell on Earth: Caucasus 509 m, Alps 218 m, the Hungarian plain 4 m, Tibet's plateau 69 m.

### Limits
- Where the climate is wrong the cities are: on Earth India is nearly empty (no monsoon), false cities sit in Kazakhstan, and the wet tropics are over-settled because cultivability saturates there.
- `HEIGHT_SCALE`, `RELIEF_SCALE` and the water cost shares are calibrated by eye or heuristic, not from historical cost ratios.
- Long tracks, up to 7200 km, still cross empty interiors between distant neighbours where the way round takes more than 1.3 times as long or does not exist.
- There are as many lights as cities; the scatter of small towns on real night maps is missing.

### Where the facts come from
- `orogen/CLAUDE.md`: *Cities*, *Roads and sea lanes*, *Objects and night lights*, *Köppen per DEM cell*, `suitability.py`, `settlements.py`, `networks.py`, `lights.py`.
- `docs/development/definitions/layers/networks.md`.

Settings and sources: [[settings-networks|Networks settings]].

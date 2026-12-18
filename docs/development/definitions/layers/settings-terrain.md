---
tags:
title: Terrain
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The settings of the terrain layer, kept per body in its map.yml.

| setting | default | unit | range | what it does |
|---|---|---|---|---|
| resolution | 0.1 | °/px | 0.05 – 1 | Pixel size of the DEM. Climate, rivers and networks read this DEM, so a finer one makes them slower too. Earth's takes about 5 s at 1° and 7.5 min at 0.1°; 0.05° has four times the cells of 0.1°. |
| seed | 0 |  |  | Picks the noise that roughens the generated relief and the coast. Same seed, same mountains. |
| area | 0 | fid |  | Only inside this area of the body's areas.gpkg; 0 is everywhere. |
| continents | 0 |  | 0: reconstructed at 0 Ma; 1: drawn in continents.gpkg | Where the land comes from: the latest snapshot's continents at 0 Ma, or your own drawing in the body's continents.gpkg. Mountains still rise where the reconstructed plates converge. Generate plates with 1 fits the plates to the drawing and sets this back to 0 ([[drawings#Plates fitted to drawn land|Plates fitted to drawn land]]). |
| fresh | 0 |  | 0: on the existing topography; 1: a new one | Build on the DEM already there (an area run blends in), or start a new one. |
| clip | 1 |  | 1: only in the area, sea level elsewhere; 0: over the whole globe | For a new DEM with an area: generated terrain only inside it and sea level outside, or over the whole globe. |

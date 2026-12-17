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

## Sources

- [Harris, Macmillan-Lawler, Rupp & Baker (2014)](https://doi.org/10.1016/j.margeo.2014.01.011)
- [Stein & Stein (1992)](https://doi.org/10.1038/359123a0)
- [Perlin (2002)](https://doi.org/10.1145/566654.566636)
- [Cortial, Peytavie, Galin & Guérin (2019), *Procedural tectonic planets*](https://doi.org/10.1111/cgf.13614)
- [Cordonnier et al. (2016), *Large scale terrain generation from tectonic uplift and fluvial erosion*](https://doi.org/10.1111/cgf.12820)
- [Cordonnier, Cani, Benes, Braun & Galin (2018), *Sculpting mountains: interactive terrain modeling based on subsurface geology*](https://doi.org/10.1109/TVCG.2017.2689022)
- [Braun & Yamato (2010), *Structural evolution of a three-dimensional, finite-width crustal wedge*](https://doi.org/10.1016/j.tecto.2009.08.032)
- [Glišović & Forte (2019), *Two deep-mantle sources for Paleocene doming and volcanism in the North Atlantic*](https://doi.org/10.1073/pnas.1816188116)
- [Crosby, Fishwick & White (2010), *Structure and evolution of the intracratonic Congo Basin*](https://doi.org/10.1029/2009GC003014)
- [England, Engdahl & Thatcher (2004), *Systematic variation in the depths of slabs beneath arc volcanoes*](https://doi.org/10.1111/j.1365-246x.2003.02132.x)
- [Morgan (1971), *Convection plumes in the lower mantle*](https://doi.org/10.1038/230042a0)
- [Roe (2005), *Orographic precipitation*](https://doi.org/10.1146/annurev.earth.33.092203.122541)
- [Fielding, Isacks, Barazangi & Duncan (1994), *How flat is Tibet?*](https://doi.org/10.1130/0091-7613(1994)022%3C0163:HFIT%3E2.3.CO;2)
- [Braun & Willett (2013)](https://doi.org/10.1016/j.geomorph.2012.10.008)

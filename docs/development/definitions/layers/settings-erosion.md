---
tags:
title: Erosion
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The settings of the erosion layer, kept per body in its map.yml.

| setting | default | unit | range | what it does |
|---|---|---|---|---|
| duration | 0.0 | Myr | 0 – 10 | How long rivers and glaciers carve the terrain; 0 is off. Each run starts again from the terrain's DEM, so runs do not stack. |
| erodibility | 1.0 | × | 0.1 – 10 | How easily rock gives way to flowing water; ×1 is the calibrated default. Higher cuts deeper valleys in the same time. |
| deposition | 1.0 |  | 0 – 3 | How readily carried sediment settles out (G in Yuan et al. 2019's law). 0 erodes only; higher fills valleys and plains. |
| glacial | 2.0 | × | 0 – 5 | How much harder ice erodes than water, as a multiple of erodibility. 0 turns glaciers off. |
| steps | 10 |  | 1 – 50 | Time steps the duration is split into. More is slower and more accurate; the result depends on it a little. |
| area | 0 | fid |  | Only inside this area of the body's areas.gpkg; 0 is everywhere. |

## Sources

- [Yuan et al. (2019)](https://doi.org/10.1029/2018JF004867)
- [Davy & Lague (2009)](https://doi.org/10.1029/2008JF001146)
- [Braun & Willett (2013)](https://doi.org/10.1016/j.geomorph.2012.10.008)
- [Hergarten (2021)](https://doi.org/10.5194/esurf-9-937-2021)

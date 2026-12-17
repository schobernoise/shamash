---
tags:
title: Hydrology
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The settings of the hydrology layer, kept per body in its map.yml.

| setting | default | unit | range | what it does |
|---|---|---|---|---|
| river_discharge | 50.0 | m³/s | 10 – 5000 | Smallest discharge that is drawn as a river. Lower draws more, smaller rivers. |
| area | 0 | fid |  | Only inside this area of the body's areas.gpkg; 0 is everywhere. |

## Sources

- [Lehman & Mulla (2014)](https://doi.org/10.1016/j.cageo.2013.04.024)
- [Mark (1984)](https://doi.org/10.1016/S0734-189X(84)80011-0)
- [Fairfield & Leymarie (1991)](https://doi.org/10.1029/90WR02658)
- [Barnes, Callaghan & Wickert (2021)](https://doi.org/10.5194/esurf-9-105-2021)
- [Strahler (1957)](https://doi.org/10.1029/TR038i006p00913)
- Fu (1981), *Scientia Atmospherica Sinica 5, 23-31*
- [Zhang et al. (2004)](https://doi.org/10.1029/2003WR002710)

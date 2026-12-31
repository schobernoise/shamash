---
tags:
title: Networks
cover:
draft: false
updated: 2026-12-31T12:00:00
ai-written: true
---
The settings of the networks layer, kept per body in its map.yml.

| setting | default | unit | range | what it does |
|---|---|---|---|---|
| cities | 100 |  | 1 – 1000 | How many cities to place, best-suited ground first. |
| largest | 1000000.0 | people | 10000.0 – 100000000.0 | Population of the largest city; the rest follow Zipf's law from it. |
| zipf | 1.0 |  | 0.5 – 2 | Zipf exponent: the r-th city has largest / r^zipf people. 1 is the classic rank-size rule; higher makes the largest city dominate. |
| spacing | 300.0 | km | 0 – 1000 | Exclusion radius around the largest city, scaled down for smaller ones, so cities keep their distance. |
| seed | 0 |  |  | Picks among equally suitable sites. Same seed, same cities. |
| navigable | 500.0 | m³/s | 50 – 10000 | Discharge from which a river carries boats, making routes along it cheaper. |
| sea_lanes | 1 |  | 1: on; 0: off | Draw shipping routes between ports. |
| area | 0 | fid |  | Only inside this area of the body's areas.gpkg; 0 is everywhere. |

## Sources

- [Tobler (1993), *Three presentations on geographical analysis and modeling*](https://escholarship.org/uc/item/05r820mz)
- [Dijkstra (1959)](https://doi.org/10.1007/BF01386390)
- [Zipf (1946)](https://doi.org/10.2307/2087063)
- [Althöfer, Das, Dobkin, Joseph & Soares (1993), *On sparse spanners of weighted graphs*](https://doi.org/10.1007/BF02189308)
- [Gabaix (1999)](https://doi.org/10.1162/003355399556133)
- [Ramankutty, Foley, Norman & McSweeney (2002)](https://doi.org/10.1046/j.1466-822x.2002.00294.x)

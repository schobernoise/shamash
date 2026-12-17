---
tags:
title: Climate
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The settings of the climate layer, kept per body in its map.yml. A body whose mean surface temperature reaches water's boiling point at its surface pressure, or water's critical point (374 °C) at any pressure, has its oceans boiled off: the climate runs dry, with no sea and no rain, the basins stay dry land, and φ greys out the ocean toggle. Its map.yml keeps `ocean: true`, so the oceans come back when the world cools.

| setting | default | unit | range | what it does |
|---|---|---|---|---|
| resolution | 1.0 | °/cell | 0.25 – 5 | Grid cell size of the climate model; the Köppen classes are worked out per terrain cell from it. Earth's climate takes about 2 s at 5°, 20 s at 1° and 27 min at 0.25°. |
| itcz_reach | 1.0 |  | 0.1 – 1 | How far the rain belt follows the sun, as a share of the Hadley cell's width. Lower keeps it near the equator. |
| dry_damping | 0.5 |  | 0.2 – 1 | How much hotter dry land runs than wet land; 1.0 turns the feedback off. |
| rainfall | 3.7 | mm/day | 1 – 10 | Global rainfall scale in mm per Earth day. The default 3.7 gives Earth about 1000 mm a year. |
| humidity | 0.8 |  | 0.3 – 1 | Relative humidity the moist heat transport assumes. Higher carries more heat poleward. |
| inland_scale | 3000.0 | km | 500 – 10000 | Distance over which air loses its moisture inland. Shorter gives drier continental interiors. |
| mixed_layer | 50.0 | m | 10 – 200 | Depth of ocean that takes part in the seasonal cycle. Deeper gives milder seasons by the sea. |

## Sources

- [Held & Hou (1980)](https://doi.org/10.1175/1520-0469(1980)037%3C0515:NASCIA%3E2.0.CO;2)
- [Hwang & Frierson (2010)](https://doi.org/10.1029/2010GL045440)
- [Alduchov & Eskridge (1996)](https://doi.org/10.1175/1520-0450(1996)035%3C0601:IMFAOS%3E2.0.CO;2)
- [Cahalan & Coakley (1981)](https://doi.org/10.1029/RG019i001p00091)
- [Williams & Kasting (1997)](https://doi.org/10.1006/icar.1997.5759)
- [Hibler (1979)](https://doi.org/10.1175/1520-0485(1979)009%3C0815:ADTSIM%3E2.0.CO;2)
- [Wagner & Eisenman (2015)](https://doi.org/10.1175/JCLI-D-14-00654.1)
- [Ferreira et al. (2014), *Climate at high-obliquity*](https://doi.org/10.1016/j.icarus.2014.09.015)
- [Stommel (1948)](https://doi.org/10.1029/TR029i002p00202)
- [Beck et al. (2018)](https://doi.org/10.1038/sdata.2018.214)
- [Kottek et al. (2006)](https://doi.org/10.1127/0941-2948/2006/0130)
- [Peel et al. (2007)](https://doi.org/10.5194/hess-11-1633-2007)

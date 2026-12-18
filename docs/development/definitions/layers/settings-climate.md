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


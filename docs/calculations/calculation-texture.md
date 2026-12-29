---
tags:
title: Texture
cover: "[[calculation-texture.webp]]"
draft: false
updated: 2026-12-29T12:00:00
ai-written: true
---
![[calculation-texture.webp]]
- The moisture ramp gives each cell its colour. Only the stops from moisture 0.6 upward take the plant colour's hue.
- Then `mixed(colour, BOREAL, cold * wet)` blends toward that dark green wherever the coldest month is below 0 °C and the ground is wet. At −20 °C and below, wet ground is fully boreal.
- Tundra, rock and snow are mixed in after that, also unchanged. Tundra (128, 120, 100) and rock (122, 104, 84) are grey-brown, though, so they don't read as green.

### Inputs
- The DEM, the [[calculation-climate|climate]]'s temperature, precipitation and sea-ice grids, and `planet.json`'s gravity, heat capacity and ocean.
- [[calculation-hydrology|Hydrology]]'s lakes and rivers.
- Settings: `seed`, `noise`, `shading`, `azimuth`, `saturation`.

### Algorithmic Steps ([[shamash-orogen]] `texture.build`)
1. Ground: the climate's temperatures brought to sea level, interpolated bilinearly to each DEM cell and lowered to its own height; rain interpolated.
2. Colour from the moisture index rain / Thornthwaite PET (Thornthwaite 1948), interpolated in its logarithm from sand (0.05) through ochre and olive to green (1) and rainforest (4).
3. Ramps on top: cold winters (coldest month 0 to −20 °C) pull wet ground to boreal and dry ground to cold desert; a cool summer (warmest 10 to 4 °C) to tundra; steep ground (0.03–0.10 m/m at 0.25°, scaled with resolution) to rock; a summer below freezing to snow.
4. Sea: a depth ramp from a turquoise fringe (0 m) over the shelf (200 m) to deep navy (6000 m); deeper than the shelf the floor is smoothed so the crust's 1° blocks do not show.
5. Sea ice from the climate's ice months, 3 to 6 months, its edge broken by noise.
6. Relief shading: a Lambertian hillshade, the sun at `azimuth` and 45° altitude, vertical exaggeration 20. The sea floor takes half of `shading`.
7. Noise: two pairs of seeded value-noise lattices (64 and 16 px) vary brightness and dryness.
8. Lakes and rivers carrying at least 1000 m³/s are painted in.
9. Saturation: mixed with its luma by `saturation` / 0.8.
10. Without an ocean (boiled off), every cell is land and the basins get the ground colour.

### The light disc
In the Texture layer's panel a disc sets `azimuth` and `shading` with one pin, over a sample hill shaded by the same formula. The pin stands where the light comes from, north at the top; its distance from the centre is the shading, 0 in the centre and 1 at the rim. The setting is written once, when you let go. Real maps can look flatter or stronger than the hill: their slopes depend on the DEM's resolution. The light of the height lenses does not change, it always comes from 315°.

### Output
- `texture.png` (opaque RGBA at the map's width) and `texture.json` (settings, seconds).

### Numbers
- 2 s at 2048 px on a 0.25° world; 8 s at 2048 px and 22 s at 7200 px with Terrain at 0.1°; the cost follows the DEM, not the image.
- Rivers of at least 1000 m³/s are the top ~8 % of segments on a test world.

### Limits
- The Köppen classes are not read: per DEM cell, a colour per class drew every class boundary as a sharp line.
- The climate's sea ice reaches about 55°, so the texture freezes much of the high-latitude sea.
- On one test world the southern polar land came out tan, not ice (a warm south pole in the climate).

Settings in [[settings-texture|Texture settings]]


> [!info] Sources 
> - Thornthwaite (1948), *An approach toward a rational classification of climate, Geographical Review 38, 55-94* 



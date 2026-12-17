---
tags:
title: Texture
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The settings of the texture layer, kept per body in its map.yml. A texture imported with Map Import replaces the painted one; see [[drawings#Importing a drawing|Importing a drawing]].

| setting | default | unit | range | what it does |
|---|---|---|---|---|
| seed | 0 |  |  | Picks the noise that breaks up the texture's colours. Same seed, same texture. |
| noise | 0.5 |  | 0 – 1 | How much the noise varies brightness and dryness. 0 gives flat colour per climate. |
| shading | 0.6 |  | 0 – 1 | How strongly the relief is shaded. 0 draws the land flat. |
| azimuth | 315.0 | ° | 0 – 360 | Where the shading's sun stands, clockwise from north. 315 is the cartographer's usual light from the northwest. |
| saturation | 0.8 |  | 0 – 1 | How vivid the colours are, from grey at 0. 0.8 is the palette as drawn. |
| vegetation | 0 |  | 0: neutral; 1: plant color | The colour of the vegetation: neutral, green as on Earth, or the plant color of the body's Biosphere. Without a Biosphere it is neutral. |

## Sources

- Thornthwaite (1948), *An approach toward a rational classification of climate, Geographical Review 38, 55-94*

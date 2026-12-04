# Texture

The settings of the texture layer, kept per body in its map.yml.

| setting | default | unit | range | what it does |
|---|---|---|---|---|
| seed | 0 |  |  | Picks the noise that breaks up the texture's colours. Same seed, same texture. |
| noise | 0.5 |  | 0 – 1 | How much the noise varies brightness and dryness. 0 gives flat colour per climate. |
| shading | 0.6 |  | 0 – 1 | How strongly the relief is shaded. 0 draws the land flat. |
| azimuth | 315.0 | ° | 0 – 360 | Where the shading's sun stands, clockwise from north. 315 is the cartographer's usual light from the northwest. |
| saturation | 0.8 |  | 0 – 1 | How vivid the colours are, from grey at 0. 0.8 is the palette as drawn. |

## Sources

- [Beck et al. (2018)](https://doi.org/10.1038/sdata.2018.214)
- [Kottek et al. (2006)](https://doi.org/10.1127/0941-2948/2006/0130)

# Tectonics

The settings of the tectonics layer, kept per body in its map.yml.

| setting | default | unit | range | what it does |
|---|---|---|---|---|
| duration | 200.0 | Myr | 10 – 1000 | How long the phase being worked on lasts. The drawing is the state this long ago; the plates turn at constant rates from there to 0 Ma. |
| step | 10.0 | Myr | 1 – 50 | Time between reconstructed snapshots. Smaller gives more frames in QGIS and GPlates, not a different present. |
| seed | 0 |  |  | Picks one of many plate layouts that generating plates can make from the same Tectonics. Change it for another layout; the same seed always gives the same plates. |
| resolution | 1.0 | °/cell | 0.5 – 5 | Grid cell size of the generated plates. Generating Earth's takes about 1 s at 5°, 3 s at 1° and 47 s at 0.5°. |

## Sources

- [Bird (2003)](https://doi.org/10.1029/2001GC000252)
- [Gurnis (1988)](https://doi.org/10.1038/332695a0)
- [Perlin (2002)](https://doi.org/10.1145/566654.566636)

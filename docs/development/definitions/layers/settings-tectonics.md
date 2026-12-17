---
tags:
title: Tectonics
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
The settings of the tectonics layer, kept per body in its map.yml.

| setting | default | unit | range | what it does |
|---|---|---|---|---|
| duration | 200.0 | Myr | 10 – 1000 | How long the plates move until the snapshot being drawn. The plates turn at constant rates over it, from the start to 0 Ma, and the star ages by as much. |
| step | 10.0 | Myr | 1 – 50 | Time between reconstructed snapshots. Smaller gives more frames in QGIS and GPlates, not a different present. |
| seed | 0 |  |  | Picks one of many plate layouts that generating plates can make from the same Tectonics. Change it for another layout; the same seed always gives the same plates. |
| resolution | 1.0 | °/cell | 0.5 – 5 | Grid cell size of the generated plates and of the crust that rides on them. Generating Earth's plates takes about 1 s at 5°, 3 s at 1° and 47 s at 0.5°; moving its crust through 200 Myr about 40 s at 1° and 3 min at 0.5°. |
| drawn | 0 |  | 0: at the start; 1: at the end | When the drawing is: at the start, duration before the snapshot, and the plates move on from it; or at the end, the snapshot itself, and the plates are turned back from it for the start (a reverse run). Between the two the plates leave gaps and overlap where seafloor is born and consumed. See [[drawings#The reverse run|The reverse run]]. |

## Sources

- [Bird (2003)](https://doi.org/10.1029/2001GC000252)
- [Gurnis (1988)](https://doi.org/10.1038/332695a0)
- [Cortial, Peytavie, Galin & Guérin (2019), *Procedural tectonic planets*](https://doi.org/10.1111/cgf.13614)
- [Clark & Royden (2000), *Topographic ooze: Building the eastern margin of Tibet by lower crustal flow*](https://doi.org/10.1130/0091-7613(2000)28%3C703:TOBTEM%3E2.0.CO;2)
- [Perlin (2002)](https://doi.org/10.1145/566654.566636)

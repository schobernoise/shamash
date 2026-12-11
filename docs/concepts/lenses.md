---
tags:
title: Lenses
cover:
draft: true
updated: 2026-12-07T01:09:36
---
Lenses are ways of looking at reality in different contexts.


## System Lenses


## Planetary Lenses


## Map Lenses
## Facts

### What it is
- A lens is a drawing of one aspect of the world, picked from a set of buttons.
- The app has three groups of lenses: system lenses in the top bar, object lenses in Σ's rail, and layer lenses under φ's map.
- The app labels them "Lenses" (top bar), "Object lenses" (Σ's rail) and "Layer lenses" (φ's bar); the headings above say System, Planetary and Map Lenses.
- The object lenses are not only planetary: the star has Main sequence and a moon has Tides.

### System lenses
- Stellar neighborhood, Galaxy, Solar system, Matrix; see [[concepts/system-lenses|System Lenses]].

### Object lenses (Σ)
- The rail switches between a body's **Objects** and its **Lenses**; a body without lenses reads "No lens for this object".
- Star: **Main sequence** (the HR diagram; its handle sets the star's mass).
- Planet: **Seasons** (top-of-atmosphere insolation over the year, Berger 1978), and **Plant color** when the planet has a Biosphere.
- Moon: **Tides**.
- Asteroid belt: none.
- Each object lens shows its own input and output fields beside the drawing.

### Layer lenses (φ)
- Tectonics: flow, plates, plate continents.
- Terrain: height, height before erosion, continents, areas.
- Climate: Köppen, temperature, precipitation, currents, winds in summer, winds in winter.
- Hydrology: rivers, lakes.
- Deserts: ergs, crests.
- Networks: roads, cities, suitability, fixed cities.
- Texture: texture.
- Several layer lenses can be on at once; hovering a lens button names what it shows.

### How it relates
- Σ: [[concepts/sigma-parameters-view|Parameters View]]; φ: [[concepts/phi-mapping-view|Mapping View]]; [[concepts/layers|Layers]].

### Where the facts come from
- `desktop/src/app/shell/top-edge.ts` (`SYSTEM_LENSES`), `desktop/src/app/sigma/lenses/lenses.ts`, `desktop/src/app/sigma/sigma-page.ts`, `desktop/src/app/phi/layers.ts` (`STACK`), `desktop/src/app/phi/lens-icons.ts` (`LENS_HELP`).
- `core/CLAUDE.md`, *Lenses*.

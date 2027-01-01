---
tags:
title: Lenses
cover:
draft: false
updated: 2026-12-17T12:36:00
---
Lenses are ways of looking at reality from different perspectives. Existing data can be combined in various ways, like e.g. a climate model looks at precipitation and temperature to model the climate, while a soil erosion model might look at the same things to model soil erosion.


![[tags/system-lens]]


![[tags/planetary-lens]]




### System lenses
- Stellar neighborhood, Galaxy, Solar system, Matrix; see [[galaxy-lens|System Lenses]].

### Object lenses (Σ)
- The rail switches between a body's **Objects** and its **Lenses**; a body without lenses reads "No lens for this object".
- Star: **Main sequence** (the HR diagram at the star's own age; its handle sets the star's mass).
- Planet: **Seasons** (top-of-atmosphere insolation over the year, Berger 1978), and **Plant color** when the planet has a Biosphere.
- Moon: **Tides**.
- Asteroid belt: none.
- Each object lens shows its own input and output fields beside the drawing.

### Layer lenses (φ)
- Tectonics: flow, plates, plate continents, seafloor age, crust thickness. The last two show at snapshots, at moments with a preview and at the present; the plates are then outlines only.
- Terrain: height, height before erosion, erosion change, continents, areas.
- Climate: Köppen, temperature, warmest month, coldest month, precipitation, sea ice, currents, winds in summer, winds in winter.
- Hydrology: rivers, lakes, runoff.
- Deserts: ergs, crests.
- Networks: roads, cities, suitability, fixed cities.
- Texture: texture.
- Several layer lenses can be on at once; hovering a lens button names what it shows.
- Rivers are as wide as their stream order, roads as their class; lakes and dunes are coloured by kind; a city's circle grows with its population compared to the world's largest city.
- The Legend shows the colours of the map with their numbers and unit, and a line for every kind of river, lake, dune and road. Colours and widths are the same in the QGIS project, except for erosion change, which QGIS stretches to the world's largest change.

### How it relates
- Σ: [[sigma-parameters-view|Parameters View]]; φ: [[phi-mapping-view|Mapping View]]; [[layers|Layers]].

### Where the facts come from
- `desktop/src/app/shell/top-edge.ts` (`SYSTEM_LENSES`), `desktop/src/app/sigma/lenses/lenses.ts`, `desktop/src/app/sigma/sigma-page.ts`, `desktop/src/app/phi/layers.ts` (`STACK`), `desktop/src/app/phi/lens-icons.ts` (`LENS_HELP`).
- `core/CLAUDE.md`, *Lenses*.

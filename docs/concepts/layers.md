---
tags:
  - mapping-view
title: Layers
cover:
draft: true
updated: 2026-12-07T01:16:52
---
Layers in shamash are a way to manage a set of hierarchically dependent geographical transformation algorithms for planets and moons. A mapping view is always connected to and georeferenced for a specific stellar object, for now only possible for earth-like planets and moons.


## Facts

### What it is
- A layer is one step of a body's map, built from the steps before it.
- Build order: Tectonics, Terrain, Climate, Hydrology, Deserts, Networks, Texture.
- Erosion is part of Terrain in the app: its settings are a card there and its duration a band on the timeline.
- Tectonics is built per body over time; every layer above it is built per [[concepts/snapshots|snapshot]], into `<body>/<step>/<body>-<years>/`.
- Building a layer again for the same snapshot replaces its build in place.
- The guide names an eighth layer, Painted; the app's stack lists the seven above.

### Where it appears in the app
- φ's stack on the left: one plane per layer, showing the layer's image, with a dot for its state.
- The hammer at the left of the bar under the map builds the shown layer for the snapshot under the playhead; Terrain has two, **DEM** and **E** (erosion).
- **Build…** in the logo menu runs every step in order.
- A layer not built yet shows a [[concepts/previews|preview]].

### States
- **built** (orange dot), **stale** (black: an input is newer than the output, or a step before it is stale), **ready** (hollow: nothing built), **off** (grey: erosion without a duration), **blocked** (grey: an input is missing; hover for the reason), and half orange for a preview.
- A changed setting does not make a layer stale.
- States are per snapshot.
- An imported DEM or texture reads built, "imported from …".

### The layers
- [[calculations/tectonics|Tectonics]]: the starting plates, their motion and continents; generated from the body's Tectonics object and its [[user-interface/wells|convection wells]], or drawn. Settings: [[development/definitions/layers/tectonics|Tectonics]].
- [[calculations/terrain|Terrain]]: the elevation (DEM) from the plates; with [[calculations/dem-erosion|erosion]]. Settings: [[development/definitions/layers/terrain|Terrain]], [[development/definitions/layers/erosion|Erosion]].
- [[calculations/climate|Climate]]: temperature, rain, winds, currents, Köppen zones. Settings: [[development/definitions/layers/climate|Climate]].
- [[calculations/hydrology|Hydrology]]: rivers, lakes, salt flats. Settings: [[development/definitions/layers/hydrology|Hydrology]].
- [[calculations/deserts|Deserts]]: sand seas (ergs) and dune crests. Settings: [[development/definitions/layers/deserts|Deserts]].
- [[calculations/networks|Networks]]: cities, roads and sea lanes, objects from recipes. Settings: [[development/definitions/layers/networks|Networks]].
- [[calculations/texture|Texture]]: a painted look of the surface from climate, height and noise. Settings: [[development/definitions/layers/texture|Texture]].

### Details
- Maps are made for a planet and its moons: one `map.yml` and Inkscape template per body.
- Terrain, Erosion, Hydrology, Deserts and Networks can run inside one drawn area instead of globally ([[guides/drawings|Drawings]]).
- Every layer has its own settings in φ's panel and its own lenses under the map ([[concepts/lenses|Lenses]]).

### Where the facts come from
- `docs/guides/general-guide.md`, *5. The layers*, *Indicators*; `docs/concepts/snapshots.md`; `docs/concepts/previews.md`.
- `desktop/src/app/phi/layers.ts` (`STACK`, `MERGED_INTO`).
- `core/CLAUDE.md`, *Snapshots*, *Layer states*, *An imported DEM and the Earth template*; `desktop/CLAUDE.md`, v0.4.3-rc.6.

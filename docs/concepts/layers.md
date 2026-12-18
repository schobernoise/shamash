---
tags:
  - mapping-view
title: Layers
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: false
---
Layers in shamash are a way to manage a set of hierarchically dependent geographical transformation algorithms for planets and moons. A mapping view is always connected to and georeferenced for a specific stellar object, for now only possible for earth-like planets and moons.

![[layers.webp]]

## State Indicators

- **built** (orange dot)
- **stale** (black: an input is newer than the output, or a step before it is stale)
- **ready** (hollow: nothing built)
- **off** (grey: erosion without a duration)
- **blocked** (grey: an input is missing; hover for the reason)
- half orange for a preview.

A changed setting does not make a layer stale. States are always per moment. An imported DEM or texture is set to *built*, "imported from …".

### The layers
- [[calculation-tectonics|Tectonics]]: the starting plates, their motion and continents; generated from the body's Tectonics object and its [[wells|convection wells]], or drawn. Settings: [[settings-tectonics|Tectonics]].
- [[calculation-terrain|Terrain]]: the elevation (DEM) from the plates; with [[calculation-dem-erosion|erosion]]. Settings: [[settings-terrain|Terrain]], [[settings-erosion|Erosion]].
- [[calculation-climate|Climate]]: temperature, rain, winds, currents, Köppen zones. Settings: [[settings-climate|Climate]].
- [[calculation-hydrology|Hydrology]]: rivers, lakes, salt flats. Settings: [[settings-hydrology|Hydrology]].
- [[calculation-deserts|Deserts]]: sand seas (ergs) and dune crests. Settings: [[settings-deserts|Deserts]].
- [[calculation-networks|Networks]]: cities, roads and sea lanes, objects from recipes. Settings: [[settings-networks|Networks]].
- [[calculation-texture|Texture]]: a painted look of the surface from climate, height and noise. Settings: [[settings-texture|Texture]].

### Details
- Maps are made for a planet and its moons: one `map.yml` and Inkscape template per body.
- Terrain, Erosion, Hydrology, Deserts and Networks can run inside one drawn area instead of globally ([[drawings|Drawings]]).
- Every layer has its own settings in φ's panel and its own lenses under the map ([[lenses|Lenses]]).

### Where the facts come from
- `docs/guides/general-desktop-guide.md`, *5. The layers*, *Indicators*; `docs/concepts/snapshots.md`; `docs/concepts/previews.md`.
- `desktop/src/app/phi/layers.ts` (`STACK`, `MERGED_INTO`).
- `core/CLAUDE.md`, *Snapshots*, *Layer states*, *An imported DEM and the Earth template*; `desktop/CLAUDE.md`, v0.4.3-rc.6.

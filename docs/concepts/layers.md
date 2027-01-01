---
tags:
  - mapping-view
title: Layers
cover: "[[layers.webp]]"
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

Changed drawings count as inputs: `cities.gpkg` for Networks, also when it is deleted, and `continents.gpkg` for Terrain and for generated plates while `terrain.continents` is 1. A changed setting does not make a layer stale. States are always per moment. An imported DEM or texture is set to *built*, "imported from …".

### Layers

- [[calculation-tectonics|Tectonics]]: the starting plates, their motion and continents; generated from the body's Tectonics object and its [[mantle-convections|convection wells]], or drawn. 
- [[calculation-terrain|Terrain]]: the elevation (DEM) from the plates; with [[calculation-dem-erosion|erosion]]. 
- [[calculation-climate|Climate]]: temperature, rain, winds, currents, Köppen zones. 
- [[calculation-hydrology|Hydrology]]: rivers, lakes, salt flats. 
- [[calculation-deserts|Deserts]]: sand seas (ergs) and dune crests. 
- [[calculation-networks|Networks]]: cities, roads and sea lanes, objects from recipes. 
- [[calculation-texture|Texture]]: a painted look of the surface from climate, height and noise.

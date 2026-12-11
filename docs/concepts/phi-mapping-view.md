---
tags:
  - mapping-view
title: Mapping View
cover:
draft: true
updated: 2026-12-07T01:40:48
---
## Facts

### What it is
- φ is the view that shows and builds the maps of one body (a planet or a moon), one layer at a time.
- Every map is georeferenced on the body's own coordinate reference system (*<Body> - Sphere / Ocentric*).
- Each body has its own `map.yml` (settings) and Inkscape template; φ needs a project folder with maps.

### Where it appears in the app
- The φ button of the mode switch in the top bar ("Mapping (φ)").
- The layer stack on the left: Tectonics, Terrain, Climate, Hydrology, Deserts, Networks, Texture, in build order; each plane shows its layer's image.
- The map in the middle; a bar under it with the layer's hammer (build), its lenses, the view switch and, for a body with oceans, the **Ocean** toggle.
- Four map views: equirectangular, north polar, south polar and globe.
- The timeline under the map: snapshots, the playhead (the moment), play, **+** to plan the next snapshot and **Apply** on Tectonics.
- The panel on the right: the layer's settings as cards (Terrain's split into the erosion card and "technical" and "algorithmic"), **Convection wells** and **Snapshots** on Tectonics, and Legend, Sources and Climate zones where they apply.
- A folder with a `world.yml` but no maps shows "no maps" with a map width and **Start maps**.
- A build locks φ: a dimmed overlay with the step (`n/N · <step>`), a bar and Cancel; layers, map, timeline and panel cannot be used meanwhile.

### How it relates
- Layers: [[concepts/layers|layers]]; their calculations under [[calculations/index|Calculations]], settings under [[development/definitions/layers/tectonics|Tectonics]], [[development/definitions/layers/terrain|Terrain]] etc.
- Time: [[concepts/snapshots|snapshots]], [[concepts/phases|phases]], [[concepts/geological-timeline|geological timeline]], [[concepts/epoch|Epoch]].
- Unbuilt layers: [[concepts/previews|previews]].
- Wells: [[user-interface/wells|convection wells]].
- Products leave through [[user-interface/export|Export]].
- Drawn inputs (plates, continents, areas, cities): [[guides/drawings|Drawings]].

### Details
- Layer dots: orange built, black stale, hollow not built yet, grey off or blocked (hover for the reason), half orange a preview.
- States are per snapshot: an older snapshot's layers are not stale because a newer snapshot's plates are newer.
- Terrain has two build cells: **DEM** builds the terrain, **E** erodes it once the snapshot's terrain and climate are built.
- The φ map has a save button (PNG or JPG of the view as shown).
- The lon/lat readout sits in the map's corner.

### Where the facts come from
- `docs/guides/general-guide.md`, *3. Maps* to *Indicators*; `docs/concepts/snapshots.md`; `docs/concepts/previews.md`; `docs/guides/drawings.md`, *Format and coordinates*.
- `desktop/src/app/phi/phi-page.ts`, `phi/layers.ts`.
- `desktop/CLAUDE.md`, round 0.3 *φ*, v0.4.0-rc.1 (Ocean), v0.4.0-rc.2 (build lock), v0.3.4-rc.1; `core/CLAUDE.md`, *Layer states*.

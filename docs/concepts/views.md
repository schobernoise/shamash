---
tags:
title: Views
cover:
draft: true
updated: 2026-12-11T20:00:00
---
## Facts

### What it is
- The app has two views, switched in the top bar: **Σ** (parameters) and **φ** (maps).
- The switch's buttons are labelled "Parameters (Σ)" and "Mapping (φ)".
- Σ edits the world: the stellar objects, their morphological objects and the lenses on them.
- φ shows and builds the maps of one body: its layers, per snapshot.

### Where it appears in the app
- The switch sits at the right end of the top bar, after the Docs button.
- It is hidden until the project exists (a world on disk); the welcome screen and the New project sheet show no switch.
- A new project opens in Σ on its star.
- The first switch to φ in a session opens the planet's Tectonics (the planet chosen in Σ, else the star's first planet); later switches return to the last φ page of the session.
- While a build runs, φ is locked and the Σ button is disabled.
- Addresses: `/sigma/<body>/<object>` and `/sigma/lens/<lens>` for Σ, `/phi/<body>/<layer>` for φ.

### How it relates
- Σ: [[concepts/sigma-parameters-view|the parameters view]], with [[concepts/morphological-objects|morphological objects]], object lenses and [[concepts/system-lenses|system lenses]].
- φ: [[concepts/phi-mapping-view|the mapping view]], with [[concepts/layers|layers]], [[concepts/snapshots|snapshots]] and [[concepts/previews|previews]].
- Both share one moment per solar system: moving φ's playhead moves the moment in Σ too ([[concepts/epoch|Epoch]]).
- In φ, the star is hidden from the top bar's bodies.

### Where the facts come from
- `desktop/src/app/shell/top-edge.ts` (mode switch), `desktop/src/app/app.routes.ts`.
- `desktop/CLAUDE.md`, *New project flow*, *The moment and the Epoch*, v0.4.0-rc.2 (build lock), round 0.3 *φ*.
- `docs/concepts/snapshots.md`.

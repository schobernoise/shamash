---
tags:
  - system-lens
title: System Lenses
cover:
draft: true
updated: 2026-12-07T01:40:17
---
## Facts

### What it is
- System lenses show the whole solar system or its surroundings, not one body.
- There are four: **Stellar neighborhood**, **Galaxy**, **Solar system** and **Matrix**.

### Where it appears in the app
- A group of icon buttons labelled "Lenses" at the top right of the top bar, in Σ only; on a narrow window one lens shows with a **More lenses** menu.
- Addresses: `/sigma/lens/neighborhood`, `/sigma/lens/galaxy`, `/sigma/lens/system`, `/sigma/lens/matrix`.
- Each drawing has a save button (PNG, JPG, SVG) at its top right.

### The four lenses
- **Stellar neighborhood**: the galaxies around the home galaxy in a box by x, y, z (kpc), each dot sized by stellar mass; one neighbourhood per world. See [[concepts/stellar-neighbourhood|Stellar Neighbourhood]].
- **Galaxy**: the active solar system's galaxy face on, with every solar system of the world that has a place in it; place a system by dragging or by radius, azimuth and height. See [[user-interface/galaxy|Galaxy]].
- **Solar system**: the active star with its planets and moons on animated orbits, the habitable zone, the frost line and, with a gas giant, the asteroid and Kuiper belts; comets as dashed ellipses. Distances are to scale, sizes are not. See [[user-interface/solar-system|Solar system]].
- **Matrix**: every value of the world as one table (entity, type, property, source, value, unit, dimension), with a filter and "hide unavailable"; property names link to their docs pages. Its CSV, YAML and PDF are saved from [[user-interface/export|Export]].

### How it relates
- The other kind: object lenses on one body (Main sequence, Seasons, Plant color, Tides), see [[concepts/lenses|Lenses]].
- The Solar system lens places asteroids at the moment ([[concepts/epoch|Epoch]]); its planets keep their animation.

### Where the facts come from
- `desktop/src/app/shell/top-edge.ts` (`SYSTEM_LENSES`), `desktop/src/app/app.routes.ts`, `desktop/src/app/lenses/matrix.ts`.
- `docs/guides/general-guide.md`, *2. Σ: the objects*; `docs/concepts/stellar-neighbourhood.md`; `docs/user-interface/galaxy.md`; `docs/user-interface/solar-system.md`; `docs/user-interface/export.md`.
- `desktop/CLAUDE.md`, *The moment and the Epoch*.

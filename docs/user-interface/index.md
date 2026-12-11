---
tags:
title: User Interface
cover:
draft: true
updated: 2026-12-07T01:14:41
---



## Parametrical View
### Stellar Object Chooser

## Facts

### The top bar, left to right
- The logo menu: **Open world…**, **New world…**, the recent folders, **Save**, **Save world as…**, **Close world**, **Export…**, **Export .yml**, **Undo**, **Redo**, **Project…**, **Build…**, **Settings…**, **About**, and the theme (Day, Night, Auto).
- The menu says "world" where the welcome screen says "project" (New world… / New project…); the guide also lists docs in the logo menu, which the app has as a top-bar button instead.
- The solar system chooser, with **New solar system…**.
- The bodies of the solar system ("Stellar objects"); hovering one unfolds its morphological objects; **+** adds a planet, a moon or an asteroid belt. In φ the star is hidden.
- The system lenses (Σ only): Stellar neighborhood, Galaxy, Solar system, Matrix.
- **History**: this session's parameter changes, newest first; a click returns the world to before a change.
- The **Epoch** pill: the moment counted from the epoch, with an **S** beside it while φ's playhead is on a snapshot.
- **Map Import** (Σ only, with a project open).
- **Export**: the table, the map products, graphics and the video.
- **Log**: every notification and build line; a dot after a build says how it ended.
- **Docs**: these pages, in the app.
- The mode switch: **Σ** (parameters) and **φ** (maps), shown once a project exists.
- The app labels the body list "Stellar objects"; the heading above says "Stellar Object Chooser" (unverified that it means the same element).

### Σ
- The rail on the left switches between the body's objects and its lenses; each object has a drawing and a panel of input and output cards.

### φ
- The layer stack on the left, the map in the middle, the bar under the map (hammer, layer lenses, four map views, Ocean), the timeline, and the panel of setting cards on the right.

### Sheets
- Sheets open over the window: New project, Build log, Export, Map Import, Settings, Docs, About.
- Failures show at the bottom right for 7 seconds, other news for 4.

### Keys
- ctrl+s saves the world; ctrl+z and ctrl+shift+z undo and redo parameter changes; the arrow keys step φ's playhead.

### Pages in this section
- [[user-interface/export|Export]]: one page for everything that leaves shamash: the value table (CSV, YAML, PDF), map products per body and snapshot, graphics and the video.
- [[user-interface/galaxy|Galaxy]]: the Galaxy lens, placing solar systems in their galaxy.
- [[user-interface/solar-system|Solar system]]: the Solar system lens, orbits, zones, belts and comets.
- [[user-interface/settings|Settings]]: the server's default values and the app's own settings (drop shadows, verbose log, system notifications).
- [[user-interface/wells|Convection wells]]: the upwellings and downwellings that shape the starting plates.

### How it relates
- [[concepts/views|Views]], [[concepts/sigma-parameters-view|Parameters View]], [[concepts/phi-mapping-view|Mapping View]], [[concepts/lenses|Lenses]], [[concepts/epoch|Epoch]].

### Where the facts come from
- `desktop/src/app/shell/top-edge.ts`; `docs/guides/general-guide.md`, *Guide*, *Indicators*; `docs/concepts/snapshots.md`.
- `desktop/CLAUDE.md`, *Export page, graphics and video*, *New project flow*, v0.4.3-rc.3 (Map Import).
- `docs/user-interface/*.md`.

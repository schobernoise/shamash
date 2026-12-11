---
tags:
  - mapping-view
title: Phases
cover:
draft: true
updated: 2026-12-07T01:41:03
---
Phases are the timespans between [[snapshots]], containing the movement of tectonic plates over time. The concept of phases is not needed in [[shamash-desktop]]

## Facts

### What it is
- shamash-orogen calls a motion over time a *phase*: one folder whose plates it moves into frames.
- A snapshot is the planet at the end of a phase.
- shamash-core names the folders after snapshots since 2026-12-05: `<body>/tectonics/temp/` while a phase is drawn, then `<body>/tectonics/<body>-<years>/`.
- orogen keeps the word in its code (`phase.py`, the `phase` argument).
- The app does not use the word: there are no phase folders, cards or labels any more.

### History
- Until 2026-12-05 the app numbered phases (`phase-1`, `phase-2`) with a Phases card and `snapshot-N` folders; snapshot IDs by the star's age replaced them, and old projects are not migrated.

### How it relates
- The motion runs from the snapshot before for the time between them; the first runs from the starting plates, `tectonics.duration` Myr before (200 by default).
- With Tectonics' `drawn` setting at "at the end", the drawing is the present and the run goes in reverse ([[guides/drawings|Drawings]]).
- The video in [[user-interface/export|Export]] plays every frame of every snapshot.
- [[concepts/snapshots|Snapshots]], [[concepts/geological-timeline|Geological Timeline]], [[calculations/tectonics|Tectonics]].

### Where the facts come from
- `orogen/CLAUDE.md`, *Phases and snapshots*.
- `core/CLAUDE.md`, *Snapshot IDs and the datum*, *Snapshots*; `docs/concepts/snapshots.md`; `docs/guides/drawings.md`, *Plates and continents*.
- `desktop/CLAUDE.md`, *Snapshot IDs and the Datum*.

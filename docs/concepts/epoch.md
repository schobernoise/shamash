---
tags:
title: Datum
cover:
draft: true
updated: 2026-12-07T01:34:05
---
Epoch is used to describe the [[moment]] in time where a solar system's star begins its life. Every solar system has its own [[geological-timeline]] and therefor an independent epoch and moment. 

At a later version, a globally linked timeline might be introduced.

## Facts

### What it is
- The app has three times per solar system: the **star's age**, the **moment** and the **epoch**.
- The star's age is the end of its newest snapshot; while snapshots exist it cannot be changed by hand.
- The moment is the time you are looking at, one per solar system, shared by its bodies, Σ and φ.
- The epoch is an instant you choose, in Ga after the star formed; at first it is the star's formation.
- The page's title above is "Datum"; the app calls it **Epoch**, and "Datum" left the code, UI and docs on 2026-12-09.
- The page above calls the epoch the moment the star begins its life; in the app that is only its default, and **to the moment** makes the current moment the epoch.

### Where it appears in the app
- The **Epoch** pill in the top bar shows the moment counted from the epoch, the two largest non-zero units, e.g. `Epoch +4 Ga 800 Ma`.
- Its popover: the epoch in Ga with **to the moment**; a field per unit (Ga, Ma, ka, a, d, h, min, s), each with − and +; the star's age with **go there**.
- **a** and **d** are the planet's own year and day (the chosen planet's, a moon's planet's, else the star's first planet's); the other units are fixed lengths.
- While φ's playhead is on a snapshot, an **S** joins the pill and opens the snapshot's name and folder.

### How it relates
- φ's playhead is the moment: moving it on a planet moves it on its moons and in Σ.
- In Σ, the belt figure and the Solar system lens place asteroids where they are at the moment.
- Moving the moment builds and changes nothing.
- [[concepts/snapshots|Snapshots]], [[concepts/geological-timeline|Geological Timeline]], [[concepts/phases|Phases]].

### Details
- The epoch and the moment are kept per star in the project's `time.yml`, not in `world.yml`; a star without a stored moment is at its current age.
- An instant is stored as whole Julian years since the star formed plus seconds into the next year.
- Computing a snapshot moves the star's age to the snapshot's end; removing the latest snapshot sets it back to the newest left.
- A snapshot that would end before another body of the same star has reached is refused, with the time it needs at least.
- φ's timeline keeps Myr.
- The page above links `[[moment]]`; there is no `moment` page under `docs/`.

### Where the facts come from
- `docs/concepts/snapshots.md`.
- `desktop/CLAUDE.md`, *The moment and the Epoch*; `desktop/src/app/shell/top-edge.ts`.
- `core/CLAUDE.md`, *The datum is the star's age*, *Snapshot IDs and the datum*; `server/CLAUDE.md`, *Time*.

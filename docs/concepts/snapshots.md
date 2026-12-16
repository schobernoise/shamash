---
tags:
title: Snapshots
cover:
draft: false
updated: 2026-12-07T01:28:02
---
Snapshots are selected moments in [[geological-timeline|time]] that have [[layers]] attached to them.

A **snapshot** is the planet at one moment: the plates have moved from the snapshot before it, over the time between them. Every layer above Tectonics is built per snapshot. A snapshot is named by its body and its star's age in years at that moment, `earth-4800000000`, shown in the app as `earth-4.8e9`; its folders carry the full name (`earth/tectonics/earth-4800000000/`, `earth/terrain/earth-4800000000/`); the one still being drawn is `earth/tectonics/temp/`. shamash-orogen calls the motion leading up to a snapshot a *phase*.

- **The timeline** runs from the starting plates to the present (0 Ma). Every computed snapshot has an **S** on the timeline, and above it a dot with the number of layers built for it. Point at them and the dots spread into one per layer, with the snapshot's name above; point at a dot to see its layer. A click on the S moves the playhead onto the snapshot; the one under the playhead is highlighted. A planned snapshot's mark names it when you point at it. Play moves forward in time; drag the playhead or step it with the arrow keys.
- **+** beside play plans the next snapshot after the latest one, with map.yml's duration. Planned snapshots live in the window until they are applied.
- **Times**: drag a mark to set how long the plates move before that snapshot; the 0 Ma end sets the latest one's. Applied snapshots other than the latest are fixed. Times snap to the step.
- **The hammer** at the left of the bar under the map generates the starting plates, their motion and continents from the planet's Tectonics and its convection wells, or regenerates them. New plates replace the starting plates; a drawn `plates.gpkg` is kept as `plates.gpkg.bak`, then the snapshots are applied again.
- **Apply**, beside the hammer, computes how the plates move up to each snapshot that is not applied yet: the motion starts at the snapshot before and runs for the time between them. Applied snapshots stay as they are, except the latest when its time changed.
- **Removing**: × under the latest snapshot removes it, the motion leading to it and every layer built for it (deleted, or kept as `.removed` by the *keep removed snapshots* setting), and sets the star's age back to the newest snapshot left. The first snapshot can't be removed.
- **S beside the Epoch**: while the playhead is on a snapshot, an S joins the Epoch pill in the top bar. It opens the snapshot's name and folder (its tectonics folder, or its first layer's for a body without Tectonics), with **open folder** in the desktop app and a symbol that copies the folder's path.
- **The moment** is one time per solar system, shared by its bodies, Σ and φ: the playhead is the moment, so moving it on one planet moves it on its moons and in Σ, where the asteroids stand where they are at that moment. Each body shows its snapshot at the moment or the last one before it. Moving the moment builds and changes nothing; it is kept in the project's `time.yml`, not in `world.yml`, and until it is moved it is the star's age.
- **The Epoch** pill in the top bar shows the moment counted from the epoch, `+4 Ga 800 Ma`. The epoch is an instant you choose, in Ga after the star formed (at first its formation); **to the moment** makes the moment the epoch. Under it the moment has a field per unit, Ga, Ma, ka, a, d, h, min and s, each with − and +; a and d are the planet's own year and day (the chosen planet's, or the system's first), the others fixed lengths. The timeline keeps Myr.
- **The star's age** is in the same popover: the end of its newest snapshot. Computing a snapshot moves it to the snapshot's end and renames the snapshot when its time changes; while snapshots exist it can't be changed by hand. **go there** moves the moment to it. A snapshot that would end before another body of the same star has reached is refused, with the time it needs at least. A body without Tectonics gets the star's age as its snapshot when it is first built.
- **Building**: the hammer under the map builds the shown layer for the snapshot under the playhead; Terrain has two, DEM for the terrain and E for its erosion, which needs the snapshot's terrain and climate. Between snapshots there is nothing to build.

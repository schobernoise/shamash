# Snapshots

A **snapshot** is the planet at one moment: the plates have moved from the snapshot before it, over the time between them. Every layer above Tectonics is built per snapshot. (map.yml and the project's folders call the motion leading up to snapshot-N *phase-N*; the window only speaks of snapshots since round 0.3.)

- **The timeline** runs from the starting plates to the present (0 Ma); each mark is labelled with the snapshot it stands for, the 0 Ma end with the latest. Play moves forward in time; drag the playhead or step it with the arrow keys.
- **+** beside play plans the next snapshot after the latest one, with map.yml's duration. Planned snapshots live in the window until they are applied.
- **Times**: drag a mark to set how long the plates move before that snapshot; the 0 Ma end sets the latest one's. Applied snapshots other than the latest are fixed. Times snap to the step.
- **The hammer** at the left of the bar under the map generates the starting plates, their motion and continents from the planet's Tectonics and its convection wells, or regenerates them. New plates replace the starting plates; a drawn `plates.gpkg` is kept as `plates.gpkg.bak`, then the snapshots are applied again.
- **Apply**, beside the hammer, computes how the plates move up to each snapshot that is not applied yet: the motion starts at the snapshot before and runs for the time between them. Applied snapshots stay as they are, except the latest when its time changed.
- **Removing**: × under the latest snapshot removes it, the motion leading to it and every layer built for it (deleted, or kept as `.removed` by the *keep removed snapshots* setting). Snapshot-1 can't be removed.
- **Building**: the hammer under the map builds the shown layer for the snapshot under the playhead. Between snapshots there is nothing to build.

# Phases and snapshots

A tectonic **phase** is a span of time; a **snapshot** is the end of a phase, the planetary layout at that moment. Snapshot-N is the end of phase-N. Every layer above Tectonics is built per snapshot.

- **The timeline** runs from the start of phase-1 to the present (0 Ma). Play moves forward in time; drag the playhead or step it with the arrow keys.
- **+** beside play sets a marker for the next phase after the latest one's present, with map.yml's duration. Markers live in the window until they are applied.
- **Durations**: drag a mark to set the duration of the phase it ends; the 0 Ma end sets the latest phase's. Applied phases other than the latest are fixed. Durations snap to the step.
- **Apply Phases**, the first of the two buttons right of the timeline's end, computes how the plates move through each phase that is not applied yet: a phase starts from the present of the one before and runs for its duration. Applied phases stay as they are, except the latest when its duration changed.
- **Generate / Regenerate plates**, the second, creates phase-1's plates, their motion and continents from the planet's Tectonics and its convection wells. New plates replace phase-1's; a drawn `plates.gpkg` is kept as `plates.gpkg.bak`, then the phases are applied again.
- **Removing**: × under the latest snapshot removes it with its phase and every layer built for it (deleted, or kept as `.removed` by the *keep removed snapshots* setting). Snapshot-1 can't be removed.
- **Building**: the hammer under the map builds the shown layer for the snapshot under the playhead. Between snapshots there is nothing to build.

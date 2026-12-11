---
tags:
title: Geological Timeline
cover:
draft: true
updated: 2026-12-07T01:34:55
---
The geological timeline is the lifetime of a solar system that begins with the creation of its parent star. All [[stellar-objects|stellar objects]] that live in a solar system are bound by this timeline and share the same [[epoch]].

## Facts

### What it is
- The app has no element named "geological timeline"; its timeline is φ's, under the map.
- φ's timeline belongs to one body: it runs from that body's starting plates to the present (0 Ma), in Myr.
- The time a solar system's bodies share is the moment and the star's age ([[concepts/epoch|Epoch]]); one moment per star, kept in `time.yml`.
- Every solar system has its own times; there is no time linking solar systems.

### Where it appears in the app
- φ's timeline: an **S** for every computed snapshot, above it a dot with the number of layers built for it; pointing spreads the dots into one per layer.
- A click on an S moves the playhead onto the snapshot.
- Play moves forward in time; drag the playhead or step it with the arrow keys.
- **+** beside play plans the next snapshot after the latest one, with `map.yml`'s duration; planned snapshots stay in the window until applied.
- Dragging a mark sets how long the plates move before that snapshot; the 0 Ma end sets the latest one's; times snap to the step.
- **Apply** computes the motion up to each snapshot not yet applied.
- Erosion's duration shows as a band on the timeline.
- × under the latest snapshot removes it; the first cannot be removed.

### How it relates
- [[concepts/snapshots|Snapshots]] are the fixed points on it; [[concepts/phases|phases]] the motion between them.
- A body without Tectonics gets the star's age as its snapshot when it is first built.
- Applied snapshots other than the latest are fixed.

### Where the facts come from
- `docs/concepts/snapshots.md`; `docs/guides/general-guide.md`, *4. Plates*, *5. The layers*.
- `desktop/CLAUDE.md`, *The moment and the Epoch*; `server/CLAUDE.md`, *Time*.

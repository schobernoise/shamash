---
draft: false
ai-written: true
updated: 2026-12-17T12:36:00
---

A timeline render previews the shown layer at many moments at once, so the history can be played as a film before anything is built at full resolution.

- **The range** lies between the start and end markers, accent brackets on the timeline. **Set start marker** and **Set end marker** in the Render preview card put them at the playhead, and they can be dragged. Without markers the range is the whole timeline, from the start of the first phase to the present. The markers and the frame count are kept per body.
- **Frames** fall on whole Myr, spread evenly over the range: one per 5 Myr by default, at most one per Myr. A frame on a snapshot whose layer is built is skipped, since the built layer shows there.
- **The resolution** is the preview resolution of [[setting-preview_resolution|Settings]]: changing it in the card changes it there.
- **Render preview** computes the frames side by side, one per processor core but one. The card counts them as they finish; Cancel stops the render and keeps the frames done so far.
- **Rendered frames show at the playhead** whether Live preview is on or not, and ▶ plays them between the markers, 400 ms each.

## Layers that need others

A frame runs every layer the shown one needs, at that moment, as previews. A Climate render where no Terrain exists computes Tectonics, Terrain and Climate for every frame; a Texture render afterwards reuses them, so the first render of a range is the slowest. Built snapshots are not read between snapshots: every moment has its own Tectonics and Terrain.

**Erosion is never part of a render**, as of any preview. It is tuned for fine terrain cells and would carve meaningless valleys at a preview's resolution.

---
draft: false
ai-written: false
updated: 2026-12-17T12:36:00
cover: "[[previews.webp]]"
---
![[previews.webp]]

A layer that is not built yet shows a preview: the real step at a coarse resolution, from the current settings, drawn faded. Changing a setting starts a new preview after a moment.

- Tectonics previews at 5°, Terrain at 1°, Climate at 5°; Hydrology, Deserts, Networks and Texture as 2000 px images. Erosion, part of the Terrain layer, has no preview: a Terrain preview is not eroded.
- A preview runs the layers it needs before it, as previews, and reuses what is built.
- The hammer under the map builds the layer at the settings' resolution; for Tectonics, **Regenerate plates** builds them at full resolution.

Previews never touch the built layers or the painting templates.

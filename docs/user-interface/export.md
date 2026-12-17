---
tags:
title: Export
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: true
---
**Export** in the top bar (an arrow out of a tray, beside the Epoch; **Export…** in the logo menu) opens one page for everything that leaves shamash. On the left the formats, on the right the **Status**: the solar system's objects, and which layers are built for the chosen snapshot.

## The table

**CSV**, **YAML** and **PDF** save every value of the world, one row each, as the Matrix lens lists them: entity, type, property, source (input, computed or unavailable), value, unit and dimension. CSV and YAML carry numbers raw; the PDF is the table in landscape.

## Maps

Choose the **body** and the **snapshot** (it starts on the one under φ's playhead, or the newest). Each export builds its product for that snapshot as a job, then copies it with every file it reads into a folder you choose, so it opens on its own; a folder that already exists is refused rather than overwritten. Without the desktop app the product stays in the project's `exports/` folder.

- **QGIS project**: the body's `.qgz` with every layer it reads.
- **Blender scene**: one solar-system scene per star (orbits, habitable zone, frost line and belts, distances as square roots), then the orbit and observer scenes of the mapped planet, with the images they read.
- **Inkscape SVG**: the body's painting template, linked to the snapshot's layers.
- **Photoshop PSD**: the body's `map.psd`, refreshed.
- **PNG images**: every raster layer built for the snapshot, each with its georeference (`.pgw` and `.aux.xml`).
- **Video**: the body's reconstruction from its starting plates to its newest snapshot, every frame of every snapshot, four a second, 1920 × 960 equirectangular: the plates in their colours, their continents and the star's age. **WebM** is recorded in the app; **MP4** (H.264) is converted from it by ffmpeg on the server, offered only when ffmpeg is installed there.

## Graphics

Every drawing has a save button at its top right: Σ's figures and object lenses, the Solar system, Stellar neighborhood and Galaxy lenses, and φ's map. **PNG** (transparent) and **JPG** (on the page colour) are twice the size on screen; **SVG** keeps the drawing as vectors with its fonts embedded. φ's map saves the view as shown, PNG or JPG only, since its layers are images.

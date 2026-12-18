---
tags:
  - application-essentials
title: Export
cover:
draft: false
updated: 2026-12-17T12:36:00
ai-written: false
---
**Export** in the top bar (an arrow out of a tray, beside the Epoch; **Export…** in the logo menu) opens the export page. On the left are the formats, on the right is the **Status** of the solar system's objects and which layers are built for the chosen snapshot.

Exporting a world is possible in many different ways, for many different target formats and workflows.

![[export-world.webp]]

## Table Export

The **Table Exports** are a means to export the whole parametric model. You can export *CSV* and *YAML* for further processing in external data pipelines. You can also download a *PDF*, if you want to print out the matrix.

It saves every value of the world, one row each, as the Matrix lens lists them: entity, type, property, source (input, computed or unavailable), value, unit and dimension. *CSV* and *YAML* export raw numbers; the *PDF* is the table in landscape.

## Maps Export

Choose the [[stellar-objects|body]] and the [[snapshots|snapshot]] (it starts on the one under φ's playhead in the [[geological-timeline|timeline]], or the newest). Each export builds its product for that snapshot, then copies it with every file into a folder you choose, so it opens on its own; a folder that already exists is refused rather than overwritten. Without the desktop app the product stays in the project's `exports/` folder.

- **QGIS project**: the body's `.qgz` with every layer available.
- **Blender scene**: one solar-system scene per star (orbits, habitable zone, frost line and belts, distances as square roots), then the orbit and observer scenes of the mapped planet, with the images they read.
- **Inkscape SVG**: the body's painting template, linked to the snapshot's layers.
- **Photoshop PSD**: the body's `map.psd`, refreshed.
- **PNG images**: every raster layer built for the snapshot, each with its georeference (`.pgw` and `.aux.xml`).
- **Video**: the body's reconstruction from its starting plates to its newest snapshot, every frame of every snapshot, four a second, 1920 × 960 equirectangular: the plates in their colours, their continents and the star's age. **WebM** is recorded in the app; **MP4** (H.264) is converted from it by ffmpeg on the server, offered only when ffmpeg is installed there.

## Graphics Exports

![[export.webp]]

Every drawing has a save button at its top right: Σ's figures and object lenses, the Solar system, Stellar neighborhood and Galaxy lenses, and φ's map. **PNG** (transparent) and **JPG** (on the page colour) are twice the size on screen; **SVG** keeps the drawing as vectors with its fonts embedded. φ's map saves the view as shown, PNG or JPG only, since its layers are images.



> [!note] Future Features #roadmap
> - Export a Styled PDF of the world, as a whole or single objects, with diagrams, maps and descriptions.
> - Export a complete latex template.

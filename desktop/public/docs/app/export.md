# Export

The Export page (the stacked-layers button left of the map) builds one product for the body and the snapshot under the playhead, then copies it with every file it reads into a folder you choose, so it opens on its own:

- **QGIS project**: the body's `.qgz` with every layer it reads.
- **Blender scene**: one solar-system scene per star (orbits, habitable zone, frost line and belts, distances as square roots), then the orbit and observer scenes of the mapped planet, with the images they read.
- **Inkscape SVG**: the body's painting template, linked to the snapshot's layers.
- **Photoshop PSD**: the body's `map.psd`, refreshed.
- **PNG images**: every raster layer built for the snapshot, each with its georeference (`.pgw` and `.aux.xml`).

A folder that already exists is refused rather than overwritten.

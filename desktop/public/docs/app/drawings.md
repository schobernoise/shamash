# Drawings

Some layers read drawings you make: the plates and continents of a phase, the continents and areas of the terrain, the fixed cities of the networks. The Drawings card lists the ones of the shown layer; **edit** opens one on the map.

- **select · move**: click a feature to select it, drag its vertices to move them. Its attributes are edited in the card; **Save** writes them, **Delete** removes the feature.
- **draw**: click to place vertices, double-click to finish; Esc restarts.
- **done** ends editing.

Every write goes to the layer's GeoPackage at once. If the file changed meanwhile (QGIS, a build), the write is refused and the drawings reload.

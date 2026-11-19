#!/usr/bin/env bash
# Written by `shamash map init` and `map refresh`; rerun either to regenerate.
# Exports each body's map.png (no grid, no channels) and one PNG per
# channel, from Inkscape. Then: shamash map georeference, map qgis, map blender.
set -euo pipefail
cd "$(dirname "$0")"
command -v inkscape >/dev/null || { echo "inkscape not found" >&2; exit 1; }

inkscape earth/inkscape/map.svg --actions="select-by-id:channel-height,channel-water,channel-night,channel-clouds,shamash-grid,shamash-orbits;object-set-attribute:style,display:none;select-clear;export-area-page;export-filename:earth/map.png;export-do"
inkscape earth/inkscape/map.svg --actions="select-by-id:channel-height;object-set-attribute:style,display:inline;select-clear;export-id:channel-height;export-id-only;export-area-page;export-png-color-mode:Gray_16;export-background:#8C8C8C;export-background-opacity:1;export-filename:earth/height.png;export-do"
inkscape earth/inkscape/map.svg --actions="select-by-id:channel-water;object-set-attribute:style,display:inline;select-clear;export-id:channel-water;export-id-only;export-area-page;export-filename:earth/water.png;export-do"
inkscape earth/inkscape/map.svg --actions="select-by-id:channel-night;object-set-attribute:style,display:inline;select-clear;export-id:channel-night;export-id-only;export-area-page;export-filename:earth/night.png;export-do"
inkscape earth/inkscape/map.svg --actions="select-by-id:channel-clouds;object-set-attribute:style,display:inline;select-clear;export-id:channel-clouds;export-id-only;export-area-page;export-filename:earth/clouds.png;export-do"
inkscape earth_moon_1/inkscape/map.svg --actions="select-by-id:channel-height,channel-water,channel-night,channel-clouds,shamash-grid;object-set-attribute:style,display:none;select-clear;export-area-page;export-filename:earth_moon_1/map.png;export-do"
inkscape earth_moon_1/inkscape/map.svg --actions="select-by-id:channel-height;object-set-attribute:style,display:inline;select-clear;export-id:channel-height;export-id-only;export-area-page;export-png-color-mode:Gray_16;export-background:#737373;export-background-opacity:1;export-filename:earth_moon_1/height.png;export-do"
inkscape earth_moon_1/inkscape/map.svg --actions="select-by-id:channel-water;object-set-attribute:style,display:inline;select-clear;export-id:channel-water;export-id-only;export-area-page;export-filename:earth_moon_1/water.png;export-do"
inkscape earth_moon_1/inkscape/map.svg --actions="select-by-id:channel-night;object-set-attribute:style,display:inline;select-clear;export-id:channel-night;export-id-only;export-area-page;export-filename:earth_moon_1/night.png;export-do"
inkscape earth_moon_1/inkscape/map.svg --actions="select-by-id:channel-clouds;object-set-attribute:style,display:inline;select-clear;export-id:channel-clouds;export-id-only;export-area-page;export-filename:earth_moon_1/clouds.png;export-do"

#!/usr/bin/env bash
set -euo pipefail

# Builds the Earth template, a map project of the seed world's Earth: Müller et al. 2019's
# last 250 Myr as snapshots, ETOPO 2022 as the last one's DEM, real cities, Blue Marble.
# Usage: build_earth_template.sh PROJECT PYGPLATES_PYTHON
# PYGPLATES_PYTHON is a Python with pygplates and orogen; pygplates is never core's dependency.

CORE="$(cd "$(dirname "$0")/.." && pwd)"
PROJECT=$(realpath -m "$1")
PYGPLATES_PYTHON=$2
CACHE="$CORE/downloads/earth"
PYTHON="$CORE/venv/bin/python"
SHAMASH=("$PYTHON" -m shamash)
MODEL="$CACHE/Muller_etal_2019_PlateMotionModel_v2.0_Tectonics"
WIDTH=10000
export GDAL_PAM_ENABLED=NO
for tool in curl sha256sum unzip gdalwarp ogr2ogr; do
    command -v "$tool" >/dev/null || { echo "$tool not found" >&2; exit 1; }
done
[ ! -e "$PROJECT" ] || { echo "$PROJECT exists already" >&2; exit 1; }
mkdir -p "$CACHE"

fetch() {
    local url=$1 name=$2 size=$3 sha=$4 attempt
    for attempt in $(seq 20); do
        [ -s "$CACHE/$name" ] && [ "$(stat -c %s "$CACHE/$name")" -ge "$size" ] && break
        curl -sSfL -C - -o "$CACHE/$name" "$url" || sleep 10
    done
    [ "$(stat -c %s "$CACHE/$name")" = "$size" ] || { echo "$name: not $size bytes after $attempt attempts" >&2; exit 1; }
    echo "$sha  $CACHE/$name" | sha256sum --check --quiet
}
fetch https://www.earthbyte.org/webdav/ftp/Data_Collections/Muller_etal_2019_Tectonics/Muller_etal_2019_PlateMotionModel/Muller_etal_2019_PlateMotionModel_v2.0_Tectonics.zip \
    Muller_etal_2019_PlateMotionModel_v2.0_Tectonics.zip 35059836 91a11e6b810f78c5dcc11c555044546d11f975a6e6ad3db83936e3ab00da632e
fetch https://www.ngdc.noaa.gov/thredds/fileServer/global/ETOPO2022/60s/60s_surface_elev_netcdf/ETOPO_2022_v1_60s_N90W180_surface.nc \
    etopo_2022_60s_surface.nc 478290125 74bbc5c23e85188d93f0beba8116babf69e1a8f160e8dc9f053bf8df01b197b6
fetch https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/bmng-topography/march/world.topo.200403.3x21600x10800.jpg \
    bmng_2004-03_21600.jpg 23655982 dd8972ee49889847f1a6c6df7f380dcd8038e8f86a1086dd48df3cae65532943
fetch https://naciscdn.org/naturalearth/10m/cultural/ne_10m_populated_places.zip \
    ne_10m_populated_places.zip 2811199 cd149186f03d2603e0410da399b980a4357d0ac32d3a2305a49ed3dffcc41d7b
[ -d "$MODEL" ] || unzip -q "$CACHE/Muller_etal_2019_PlateMotionModel_v2.0_Tectonics.zip" -d "$CACHE"

"${SHAMASH[@]}" map init earth "$PROJECT"
rm "$PROJECT/earth/assets/night.png" "$PROJECT/earth/assets/clouds.png"
python3 - "$PROJECT/earth/inkscape/map.svg" <<'EOF'
import re, sys
from pathlib import Path

svg = Path(sys.argv[1])
text, removed = re.subn(r'<image id="sample-(night|clouds)" [^>]*/>', "", svg.read_text(encoding="utf-8"))
if removed != 2:
    sys.exit("{}: found {} of the 2 sample night and clouds images".format(svg, removed))
svg.write_text(text, encoding="utf-8")
EOF
"${SHAMASH[@]}" map set "$PROJECT" --body earth \
    --set tectonics.duration=5 --set tectonics.step=5 --set tectonics.drawn=1 \
    --set terrain.resolution=0.036 --set erosion.duration=0 \
    --set networks.cities=300 --set networks.largest=35676000

read -r STAR_AGE RADIUS < <("$PYTHON" - "$PROJECT" <<'EOF'
import sys
import shamash as sh
from pathlib import Path

with sh.god.scope():
    sh.services.Worldloader().load(Path(sys.argv[1]) / "world.yml")
    sun = sh.god.summons("sol")
    print(sh.services.snapshots.age_years(sun) / 1e9, sh.god.summons("earth").radius)
EOF
)
"$PYGPLATES_PYTHON" "$CORE/scripts/earth_history.py" "$MODEL" "$PROJECT/earth/tectonics" \
    --star-age "$STAR_AGE" --radius "$RADIUS"
LATEST=$(ls "$PROJECT/earth/tectonics" | sort | tail -1)

gdalwarp -q -overwrite -r average -ts "$WIDTH" $((WIDTH / 2)) -te -180 -90 180 90 -ot Float32 -of ENVI \
    "NETCDF:$CACHE/etopo_2022_60s_surface.nc:z" "$CACHE/etopo_$WIDTH.raw"
"$PYTHON" - "$CACHE/etopo_$WIDTH.raw" "$PROJECT/earth/terrain/$LATEST" "$RADIUS" <<'EOF'
import sys
from pathlib import Path

import numpy
from orogen import dem, depressions, grid as grids

ELEVATION = (-11200.0, 9200.0)
SHALLOWEST_KEPT = 10.0
raw, out, radius = Path(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3])
grid = grids.Grid(360 / int(raw.stem.split("_")[1]))
heights = numpy.fromfile(raw, numpy.float32).reshape(grid.height, grid.width).astype(float)
heights = numpy.clip(heights, *ELEVATION)
filled, label, _ = depressions.flood(heights, heights > 0, grid)
filled = numpy.asarray(filled).reshape(heights.shape)
deepest = numpy.zeros(label.max() + 1)
numpy.maximum.at(deepest, label[label >= 0], (filled - heights)[label >= 0])
shallow = (label >= 0) & (deepest[numpy.maximum(label, 0)] < SHALLOWEST_KEPT)
heights = numpy.where(shallow, filled, heights)
print("{} of {} depressions shallower than {} m filled".format(
    int((deepest < SHALLOWEST_KEPT).sum()), deepest.size, SHALLOWEST_KEPT))
dem.imported(heights, grid, out, ELEVATION, radius, "ETOPO 2022 60″ (NOAA NCEI)")
EOF
rm "$CACHE/etopo_$WIDTH.raw" "$CACHE/etopo_$WIDTH.hdr"

"${SHAMASH[@]}" map climate "$PROJECT"
"${SHAMASH[@]}" map hydrology "$PROJECT"
"${SHAMASH[@]}" map deserts "$PROJECT"
mkdir -p "$PROJECT/earth/networks"
ogr2ogr -f GPKG -nln cities -nlt POINT -dialect SQLite \
    -sql "SELECT NAME AS name, POP_MAX AS population, Geometry FROM ne_10m_populated_places ORDER BY POP_MAX DESC LIMIT 300" \
    "$PROJECT/earth/networks/cities.gpkg" "/vsizip/$CACHE/ne_10m_populated_places.zip/ne_10m_populated_places.shp"
"${SHAMASH[@]}" map networks "$PROJECT"
"${SHAMASH[@]}" map import "$PROJECT" --file "$CACHE/bmng_2004-03_21600.jpg" --as texture -y
rm "$PROJECT/earth/terrain/$LATEST/relief.png"
cat >>"$PROJECT/ATTRIBUTION.md" <<'EOF'

The Earth template is built by shamash-core's `scripts/build_earth_template.sh` from
these sources; none of them is shamash's own work. The Moon and `earth/assets/` are the
sample data credited above (the sample night lights and clouds are left out).

| What | Source | Terms |
|---|---|---|
| `earth/tectonics/` (Earth's history, the last 250 Myr in 50 snapshots, converted to orogen's form) | R. D. Müller, S. Zahirovic, S. E. Williams et al. (2019), *A Global Plate Model Including Lithospheric Deformation Along Major Rifts and Orogens Since the Triassic*, Tectonics 38, https://doi.org/10.1029/2018TC005462, model v2.0 from EarthByte: https://www.earthbyte.org/webdav/ftp/Data_Collections/Muller_etal_2019_Tectonics/ | CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/; the converted snapshots are under the same licence |
| `earth/terrain/` (the last snapshot's DEM, averaged to 10000 × 5000, depressions shallower than 10 m filled) | NOAA National Centers for Environmental Information, *ETOPO 2022 15 Arc-Second Global Relief Model*, 60″ surface version, doi:10.25921/fd45-gt74 | U.S. government work, free for any use except navigation; credit NOAA NCEI |
| `earth/texture/` | NASA Earth Observatory, *Blue Marble: Next Generation*, March 2004 (Reto Stöckli), 21600 × 10800 with topography | NASA imagery, not copyrighted in the U.S.; credit NASA Earth Observatory |
| `earth/networks/cities.gpkg` (the 300 most populous places by `POP_MAX`) | Natural Earth, 1:10m cultural vectors, populated places: https://www.naturalearthdata.com | Public domain |

Climate, hydrology, deserts and networks are shamash's own, built on these.
EOF
du -sh "$PROJECT"/earth/*/ "$PROJECT"

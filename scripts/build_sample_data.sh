#!/usr/bin/env bash
# Builds the sample Earth and Moon that `shamash map init earth DIR` starts
# from with the seed world, into src/shamash/data/sample/, from public-domain
# and freely usable data; the ATTRIBUTION.md it writes there credits each
# source. Development only: it needs curl, GDAL, ImageMagick and python3, and
# downloads about 560 MB once, into downloads/sample/ (gitignored).
set -euo pipefail
cd "$(dirname "$0")/.."
CACHE=downloads/sample
OUT=src/shamash/data/sample
export GDAL_PAM_ENABLED=NO  # no .aux.xml beside what we write
for tool in curl gdalwarp gdal_translate gdal_calc ogr2ogr magick python3; do
    command -v "$tool" >/dev/null || { echo "$tool not found" >&2; exit 1; }
done
mkdir -p "$CACHE" "$OUT/earth" "$OUT/earth_moon_1"

fetch() { # URL FILE: download once into the cache
    [ -s "$CACHE/$2" ] || curl -sSfL --retry 3 -o "$CACHE/$2" "$1"
}
fetch https://naciscdn.org/naturalearth/50m/physical/ne_50m_land.zip ne_50m_land.zip
fetch https://naciscdn.org/naturalearth/50m/physical/ne_50m_lakes.zip ne_50m_lakes.zip
fetch https://svs.gsfc.nasa.gov/vis/a010000/a012500/a012564/frames/5400x2700_2x1_60p/world.topo.2004-03.png bmng_2004-03.png
fetch https://eoimages.gsfc.nasa.gov/images/imagerecords/144000/144898/BlackMarble_2016_3km.jpg blackmarble_2016_3km.jpg
fetch https://eoimages.gsfc.nasa.gov/images/imagerecords/57000/57747/cloud_combined_8192.tif clouds_8192.tif
fetch https://svs.gsfc.nasa.gov/vis/a000000/a004700/a004720/lroc_color_poles_4k.tif lroc_color_poles_4k.tif
fetch https://svs.gsfc.nasa.gov/vis/a000000/a004700/a004720/ldem_16_uint.tif ldem_16_uint.tif
fetch https://www.ngdc.noaa.gov/thredds/fileServer/global/ETOPO2022/60s/60s_surface_elev_netcdf/ETOPO_2022_v1_60s_N90W180_surface.nc etopo_2022_60s_surface.nc

# grey ELEVATION LOW: metres to the 8-bit grey of a height range starting at
# LOW in 80 m steps, sea level exactly on a grey step. Rounded away from sea
# level, so every metre of land stays land and every depression stays sea.
grey() {
    local sea=$((-$2 / 80))
    echo "clip(where($1 > 0, $sea + ceil($1 / 80.0), where($1 < 0, $sea + floor($1 / 80.0), $sea)), 0, 255)"
}

# Earth: Blue Marble for March (the scene shows the vernal equinox), ETOPO
# 2022 averaged down, Black Marble and the cloud mosaic as colour + alpha.
magick "$CACHE/bmng_2004-03.png" -quality 88 "$OUT/earth/surface.jpg"
gdalwarp -q -overwrite -r average -ts 5400 2700 -te -180 -90 180 90 \
    "NETCDF:$CACHE/etopo_2022_60s_surface.nc:z" "$CACHE/etopo_5400.tif"
gdal_calc -A "$CACHE/etopo_5400.tif" --outfile="$CACHE/earth_grey.tif" --type=Byte \
    --overwrite --quiet --calc="$(grey A -11200)"
gdal_translate -q -of PNG "$CACHE/earth_grey.tif" "$OUT/earth/height.png"
magick "$CACHE/blackmarble_2016_3km.jpg" -resize '5400x2700!' -colorspace gray \
    -level 6%,100% -alpha copy -fill '#ffcf7a' -colorize 100 \
    -define png:compression-level=9 "$OUT/earth/night.png"
magick "$CACHE/clouds_8192.tif" -resize '4096x2048!' -colorspace gray -alpha copy \
    -fill white -colorize 100 -define png:compression-level=9 "$OUT/earth/clouds.png"

# The Moon: LROC colour; LOLA heights are (value - 20000) / 2 metres, and the
# subtraction must be in floats -- in uint16 every depth below the datum wraps.
magick "$CACHE/lroc_color_poles_4k.tif" -quality 88 "$OUT/earth_moon_1/surface.jpg"
gdal_translate -q -r average -outsize 4096 2048 "$CACHE/ldem_16_uint.tif" "$CACHE/ldem_4096.tif"
gdal_calc -A "$CACHE/ldem_4096.tif" --outfile="$CACHE/moon_grey.tif" --type=Byte \
    --overwrite --quiet --calc="$(grey '((A.astype(float64) - 20000) / 2.0)' -9200)"
gdal_translate -q -of PNG "$CACHE/moon_grey.tif" "$OUT/earth_moon_1/height.png"

# Natural Earth land and lakes as SVG path data in degrees (x = lon + 180,
# y = 90 - lat), which the template scales to its width.
for layer in land lakes; do
    ogr2ogr -f GeoJSON -lco COORDINATE_PRECISION=3 "$CACHE/ne_$layer.geojson" \
        "/vsizip/$CACHE/ne_50m_$layer.zip/ne_50m_$layer.shp"
    python3 - "$CACHE/ne_$layer.geojson" "$OUT/earth/$layer.path" <<'EOF'
import json, sys
source, target = sys.argv[1:]
rings = []
for feature in json.load(open(source))["features"]:
    geometry = feature["geometry"]
    polygons = geometry["coordinates"]
    for polygon in polygons if geometry["type"] == "MultiPolygon" else [polygons]:
        for ring in polygon:
            rings.append("M" + " ".join("%.2f,%.2f" % (lon + 180, 90 - lat) for lon, lat in ring) + "Z")
open(target, "w").write("".join(rings) + "\n")
EOF
done

printf 'elevation: [-11200.0, 9200.0]\n' >"$OUT/earth/sample.yml"
printf 'elevation: [-9200.0, 11200.0]\n' >"$OUT/earth_moon_1/sample.yml"

cat >"$OUT/ATTRIBUTION.md" <<'EOF'
# Sample data

The sample Earth and Moon that `shamash map init earth DIR` starts from with
the seed world are built by `scripts/build_sample_data.sh` from these
sources, downsampled; none of them is shamash's own work.

| File | Source | Terms |
|---|---|---|
| `earth/surface.jpg` | NASA Earth Observatory, *Blue Marble: Next Generation*, March 2004 (Reto Stöckli), via the NASA Scientific Visualization Studio: https://svs.gsfc.nasa.gov/12564 | NASA imagery, not copyrighted in the U.S.; credit NASA |
| `earth/height.png` | NOAA National Centers for Environmental Information, *ETOPO 2022 15 Arc-Second Global Relief Model*, 60″ surface version, doi:10.25921/fd45-gt74 | U.S. government work, free for any use except navigation; credit NOAA NCEI |
| `earth/night.png` | NASA Earth Observatory, *Earth at Night (Black Marble) 2016*: https://earthobservatory.nasa.gov/features/NightLights | NASA imagery; credit NASA Earth Observatory |
| `earth/clouds.png` | NASA Visible Earth, *Blue Marble: Clouds*: https://visibleearth.nasa.gov/images/57747 | NASA imagery; credit NASA |
| `earth/land.path`, `earth/lakes.path` | Natural Earth, 1:50m physical vectors: https://www.naturalearthdata.com | Public domain |
| `earth_moon_1/surface.jpg`, `earth_moon_1/height.png` | NASA's Scientific Visualization Studio, *CGI Moon Kit* (Ernie Wright; Noah Petro), from the LRO LROC WAC colour mosaic and the LOLA DEM: https://svs.gsfc.nasa.gov/4720 | NASA imagery; credit NASA's Scientific Visualization Studio |

Heights are 8-bit greys in 80 m steps: Earth over −11200..+9200 m, sea level
on grey 140; the Moon over −9200..+11200 m, its datum (1737.4 km) on grey 115.
EOF
du -sh "$OUT"/*/* "$OUT"

#!/usr/bin/env bash
set -euo pipefail

# Beck et al. 2018, https://doi.org/10.1038/sdata.2018.214, the map climate.py is
# calibrated against. Data: https://doi.org/10.6084/m9.figshare.6396959

REPO="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$REPO/downloads/koppen"
ARCHIVE="$OUT/Beck_KG_V1.zip"
URL="https://ndownloader.figshare.com/files/12407516"
WANTED=(Beck_KG_V1_present_0p5.tif legend.txt)

mkdir -p "$OUT"
if [ ! -f "$ARCHIVE" ]; then
    curl -fL --retry 3 -o "$ARCHIVE.part" "$URL"
    mv "$ARCHIVE.part" "$ARCHIVE"
fi
cd "$OUT"
unzip -o "$(basename "$ARCHIVE")" "${WANTED[@]}"
ls -l "${WANTED[@]}"
